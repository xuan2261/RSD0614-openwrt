#!/usr/bin/env python3
"""Export final kernel evidence and check generated config. No router access."""
from pathlib import Path
import argparse,hashlib,json,re,shutil,struct
from harden_source import DISABLE_KERNEL,IRQ_SAFE_BLOCK

def parse_elf32_le_kmod_info(data):
    """Parse an ELF32 little-endian MIPS relocatable .ko and extract undef symbols, .modinfo, and .bss size."""
    if len(data)<52 or data[:4]!=b'\x7fELF':
        raise ValueError('rtl8192cd.ko is not a valid ELF file')
    if data[4]!=1 or data[5]!=1:
        raise ValueError('rtl8192cd.ko is not ELF32 little-endian')
    e_type,e_machine,_,_,_,e_shoff,_,_,_,_,e_shentsize,e_shnum,e_shstrndx=struct.unpack_from('<HHIIIIIHHHHHH',data,16)
    if e_type!=1 or e_machine!=8:
        raise ValueError(f'rtl8192cd.ko unexpected ELF type/machine: {e_type}/{e_machine}')
    if e_shoff==0 or e_shentsize<40 or e_shnum==0 or e_shoff+e_shentsize*e_shnum>len(data):
        raise ValueError('rtl8192cd.ko has invalid ELF section header table')
    secs=[struct.unpack_from('<10I',data,e_shoff+i*e_shentsize) for i in range(e_shnum)]
    if e_shstrndx>=len(secs):
        raise ValueError('rtl8192cd.ko has invalid e_shstrndx')
    shstr_off,shstr_sz=secs[e_shstrndx][4],secs[e_shstrndx][5]
    if shstr_off+shstr_sz>len(data):
        raise ValueError('rtl8192cd.ko .shstrtab out of bounds')
    shstr=data[shstr_off:shstr_off+shstr_sz]
    def cstr(buf,off):
        if off>=len(buf):raise ValueError('ELF string offset out of bounds')
        z=buf.find(b'\x00',off)
        return buf[off:z] if z>=0 else buf[off:]
    undef_global=set();defined_global=set();modinfo=b'';bss_bytes=0;saw_symtab=False
    for sh_name,sh_type,_sh_flags,_sh_addr,sh_off,sh_size,sh_link,_sh_info,_sh_align,sh_entsize in secs:
        sname=cstr(shstr,sh_name)
        if sh_type!=8 and sh_off+sh_size>len(data):
            raise ValueError('ELF section exceeds file bounds: '+sname.decode('ascii','replace'))
        if sname==b'.modinfo':
            modinfo=data[sh_off:sh_off+sh_size]
        elif sname==b'.bss':
            bss_bytes=sh_size
        if sh_type==2:
            saw_symtab=True
            if sh_link>=len(secs) or sh_entsize<16 or (sh_size%sh_entsize)!=0:
                raise ValueError('Invalid ELF SHT_SYMTAB section')
            str_off,str_sz=secs[sh_link][4],secs[sh_link][5]
            if str_off+str_sz>len(data):
                raise ValueError('Invalid ELF SHT_STRTAB bounds')
            strtab=data[str_off:str_off+str_sz]
            for off in range(sh_off,sh_off+sh_size,sh_entsize):
                st_name,_st_val,_st_sz,st_info,_st_other,st_shndx=struct.unpack_from('<IIIBBH',data,off)
                bind=st_info>>4
                if st_name!=0 and bind==1:
                    sym=cstr(strtab,st_name).decode('ascii')
                    if st_shndx==0:
                        undef_global.add(sym)
                    else:
                        defined_global.add(sym)
    if not saw_symtab:
        raise ValueError('rtl8192cd.ko missing SHT_SYMTAB section')
    modinfo_entries=[x.decode('ascii','replace') for x in modinfo.split(b'\x00') if x]
    if not any(x.startswith('license=GPL') for x in modinfo_entries):
        raise ValueError('rtl8192cd.ko missing GPL license in .modinfo')
    return {'undef_symbols':sorted(undef_global),'defined_symbols':sorted(defined_global),'modinfo':modinfo_entries,'bss_bytes':bss_bytes}

def parse_system_map_ksymtab(text):
    return set(re.findall(r'^[0-9a-fA-F]+\s+[rRdD]\s+__ksymtab_(\S+)$',text,re.M))

def export(tree,out,log,port_fingerprint='NOT_RECORDED',project_commit='NOT_AVAILABLE',builder_image_id='NOT_RECORDED'):
    tree=Path(tree);out=Path(out);dest=out/'kernel-evidence';dest.mkdir(parents=True,exist_ok=True)
    candidates=list((tree/'build_dir').glob('target-*/linux-realtek_rtl8197f/linux-4.14.187/.config'))
    if len(candidates)!=1:raise ValueError(f'Expected one generated kernel config, found {len(candidates)}')
    linux=candidates[0].parent;config=candidates[0].read_text()
    active=dict(re.findall(r'^(CONFIG_\w+)=(.*)$',config,re.M))
    for key in DISABLE_KERNEL:
        if active.get(key) in ('y','m'):raise ValueError('Unwanted driver/splitter survived config merge: '+key)
    for key in ('CONFIG_MTD_SPI_NOR','CONFIG_SPI_SHEIPA','CONFIG_SOC_RTL8197F','CONFIG_SERIAL_8250','CONFIG_SERIAL_8250_CONSOLE','CONFIG_SERIAL_8250_DW','CONFIG_NET_RTL819X','CONFIG_RTL8366_SMI','CONFIG_RTL8367B_PHY','CONFIG_PCI','CONFIG_WIRELESS','CONFIG_WIRELESS_EXT'):
        if active.get(key)!='y':raise ValueError('Required kernel feature missing: '+key)
    ethsrc=linux/'drivers/net/ethernet/rtl819x/rtl819x-eth.c'
    if not ethsrc.is_file():raise ValueError('Missing compiled rtl819x-eth.c: '+str(ethsrc))
    ethtext=ethsrc.read_text()
    for token in (
        'New_swNic_program_regs(false);',
        'New_swNic_program_regs(true);',
        'REG32(MACCTRL1) |= CF_CMAC_CLK_SEL;',
        'iimr &= ~(PKTHDR_DESC_RUNOUT_IE_ALL | MBUF_DESC_RUNOUT_IE_ALL);',
        'bool is_vg = ((REG32(0xB8000000) & 0xFFFFF000u) == 0x81970000u);',
        'REG32(0xB8000850) = 0x579fff7fu;',
        'u32 rx_delay = (p0_rx_delay >= 0) ? ((u32)p0_rx_delay & 7u) : (is_vg ? 7u : 5u);',
        '(v & ~(0x7Fu << 4)) | (0x48u << 4);',
        '(v & ~(0x3Fu << 12)) | (1u << 12);',
        'REG32(RTL819X_SWCORE_BASE + 0x457C) = 0x00fc00ffu;',
        'REG32(RTL819X_SWCORE_BASE + 0x45C4) = 0x00fc00ffu;',
        'if (used > 400 && rx == stall_prev_rx)',
        'if (hang_cnt >= 25)',
        'bool pressure = runout || used > 400;',
        'if (skb_is_nonlinear(skb) && skb_linearize(skb))',
        'if (eth_skb_pad(skb))',
        'rtl819x_new_desc_active()',
        'if (of_machine_is_compatible("rockspace,rsd0614"))',
        'fabric_gw_rearm = 0;',
        'static int dp_heartbeat;',
        'module_param(dp_heartbeat, int, 0644);',
        'else if (beat && (dp_heartbeat || pc == 1024))',
        'if (New_swNic_init(rxcnt, txcnt, RTL819X_CLUSTER_SIZE) != 0)',
        'netif_carrier_on(dev);',
        'if (likely(napi_complete_done(napi, rx_done)))',
        'New_swNic_txFree()',
        'get_unaligned_be16(',
        'rtl8367s_vlan_jack_mask((u16)nicTx.vid)',
    ):
        if token not in ethtext:raise ValueError('RTL8197FH-VG RGMII/newdesc/heartbeat/threshold/hang-init/v5.7.6 patch missing from compiled rtl819x-eth.c: '+token)
    if 'used > 256' in ethtext:raise ValueError('Stale used > 256 threshold survived in compiled rtl819x-eth.c')
    swnicsrc=linux/'drivers/net/ethernet/rtl819x/rtl819x_swnic.c'
    if not swnicsrc.is_file():raise ValueError('Missing compiled rtl819x_swnic.c: '+str(swnicsrc))
    swnictext=swnicsrc.read_text()
    for token in (
        'struct rtl_new_rx_desc',
        'struct rtl_new_tx_desc',
        'BUILD_BUG_ON(sizeof(struct rtl_new_rx_desc) != 24);',
        'BUILD_BUG_ON(sizeof(struct rtl_new_tx_desc) != 24);',
        'bool rtl819x_use_new_desc(void)',
        'bool rtl819x_new_desc_active(void)',
        'void New_swNic_program_regs(bool post_start)',
        'TX_PKTHDR_SHORTCUT_LSO',
        'REG32(DMA_CR1) = (txCnt - 1) * sizeof(struct rtl_new_tx_desc);',
        'REG32(DMA_CR4) = TX_RING0_TAIL_AWARE;',
        'New_swNic_receive_newdesc',
        'if (len < ETH_HLEN + 4 || len > size_of_cluster)',
        'rxCnt = 0;',
        'if (!new_desc_active)',
        'REG32(CPUICR) |= TXFD;',
        'int New_swNic_txFree(void)',
        'dma_addr_t dma = tx_ri[txDoneIdx].dma;',
    ):
        if token not in swnictext:raise ValueError('RTL8197FH-VG 6-dword new-descriptor engine missing from compiled rtl819x_swnic.c: '+token)
    if swnictext.count('if (len < ETH_HLEN + 4 || len > size_of_cluster)')!=2:
        raise ValueError('Expected RX runt len < ETH_HLEN + 4 guard in BOTH newdesc and legacy RX paths of rtl819x_swnic.c')
    if '& ~(1u << 29)' in swnictext:raise ValueError('CPUICR bit 29 (BUSBURST_128WORDS) clobber survived in compiled rtl819x_swnic.c')
    sw8367src=linux/'drivers/net/phy/rtl8367b.c'
    if not sw8367src.is_file():raise ValueError('Missing compiled rtl8367b.c: '+str(sw8367src))
    sw8367text=sw8367src.read_text()
    for token in (
        'static int rtl8367s_set_max_len_1552(struct rtl8366_smi *smi)',
        'static int rtl8367s_clear_stale_vlans(struct rtl8366_smi *smi)',
        'g_rtl8367s_dirty_4k_vids',
        'EXPORT_SYMBOL(rtl8367s_vlan_jack_mask);',
        'rtl8366_smi_rmwr(smi, 0x1200, 0x6000, 0x6000);',
        'rtl8366_smi_rmwr(smi, 0x0884, 0x0003, 0x0003);',
        'rtl8366_smi_write_reg(smi, 0x088c, 0x0610);',
        'rtl8366_smi_write_reg(smi, 0x088d, 0x0610);',
        '(void)rtl8367s_set_max_len_1552(smi);',
        'err = rtl8367s_set_max_len_1552(smi);',
        'err = rtl8367s_clear_stale_vlans(smi);',
        'if (!timeout--)',
        'g_rtl8367s_known',
    ):
        if token not in sw8367text:raise ValueError('RTL8367S 1552B max-frame / stale-VLAN cleanup / jack-mask / PHY poll fix missing from compiled rtl8367b.c: '+token)
    regssrc=linux/'drivers/net/ethernet/rtl819x/rtl819x_regs.h'
    if not regssrc.is_file():raise ValueError('Missing compiled rtl819x_regs.h: '+str(regssrc))
    regstext=regssrc.read_text()
    for token in (
        '#define CPUQDM0',
        '#define TX_PKTHDR_SHORTCUT_LSO',
        '#define CF_RXDESC_OFFSET',
        '#define CF_TXDESC_OFFSET',
        '#define MACCTRL1',
        '#define CF_CMAC_CLK_SEL',
    ):
        if token not in regstext:raise ValueError('RTL8197FH-VG new-descriptor register defs missing from compiled rtl819x_regs.h: '+token)
    pcisrc=linux/'arch/mips/pci/pci-realtek.c'
    if not pcisrc.is_file():raise ValueError('Missing compiled pci-realtek.c: '+str(pcisrc))
    pcitext=pcisrc.read_text()
    for token in (
        'if ((sr_r32(REALTEK_SR_REG_ID) & 0xFFFFF000u) == 0x81970000u)',
        'realtek_pcie_mdio_write(rpc, 0x08, 0x3101);',
        'mdelay(290);',
        'for (attempt = 1; attempt <= 3; attempt++)',
        'sr_w32(val & ~BIT(14), REALTEK_SR_CLKMANAGE);',
        '~(mask << s)',
        'IS_ERR(rpc->clk)',
    ):
        if token not in pcitext:raise ValueError('RTL8197FH-VG 40MHz PCIe MDIO/reset/retry/cfg-mask hardening missing from compiled pci-realtek.c: '+token)
    src=linux/'drivers/mtd/spi-nor/spi-nor.c'
    source=src.read_text()
    if not re.search(r'"bh25q64"\s*,\s*INFO\(0x684017',source):raise ValueError('BH25Q64 patch missing from compiled source')
    sheipasrc=linux/'drivers/spi/spi-sheipa.c';sheipatext=sheipasrc.read_text()
    for token in (
        'spi-sheipa: getdr RFNE timeout',
        'spi-sheipa: spi_flash_wait_busy TIMEOUT',
        'spi-sheipa: flash_wait_busy TIMEOUT',
        'if (clk_div < 28)',
        'DEFINE_MUTEX(sheipa_xfer_lock)',
        'while (t > 0 && !sheipa_xfer_err)',
        'if (tmp > 0 && !sheipa_xfer_err)',
    ):
        if token not in sheipatext:raise ValueError('Hardened bounded spi-sheipa guard missing from compiled source: '+token)
    if sheipatext.count('sheipa_xfer_err = -EIO;')<3:
        raise ValueError('Expected sheipa_xfer_err = -EIO in getdr RFNE timeout plus wait_busy SR_TXE & timeout paths')
    if 'while (1) {' in sheipatext:raise ValueError('Unbounded polling loop survived in compiled spi-sheipa.c')
    irqsrc=linux/'arch/mips/realtek/irq.c';irqtext=irqsrc.read_text()
    if IRQ_SAFE_BLOCK not in irqtext:raise ValueError('RSD0614 M3 direct-IRQ mask hardening missing from compiled source')
    if 'ic_w32(mips_chip_irqs' in irqtext:raise ValueError('K13 regression: IP2 chained handler still W1C-clears mips_chip_irqs in arch/mips/realtek/irq.c')
    surveysrc=linux/'arch/mips/realtek/rsd0614_survey.c'
    if not surveysrc.is_file():raise ValueError('Missing compiled omnibus survey source: '+str(surveysrc))
    surveytext=surveysrc.read_text()
    for token in (
        'of_machine_is_compatible("rockspace,rsd0614")',
        'proc_create("rsd0614_hw_survey", 0400, NULL, &rsd0614_hw_survey_fops)',
        '.write = NULL,',
        'proc_create("rsd0614_probe", 0600, NULL, &rsd0614_probe_fops)',
        'rsd0614_wlan_active("eth0")',
        'rsd0614_pcie0_enumerated()',
        'mutex_trylock(&rtl865x_hal_lock)',
        'SWCORE_SKIPPED=hal_busy',
        'rsd0614_pcie0_mdio_write(0x08U, 0x3101U);',
        'if (gimr & BIT(21))',
        "if (*cmd == '\\0')",
        'RSD0614_MDCIOCR_REG',
        'RSD0614_PINMUX_SMI_GPIO',
        '0x13C2U, 0x0249U',
        'orig_64 = sr_r32(REALTEK_SR_WLAN_EN);',
        'sr_w32(orig_64, REALTEK_SR_WLAN_EN);',
        'if ((ltssm & 0x1fU) == 0x11U)',
        'RSD0614_PCIE0_EP_CFG',
        'late_initcall(rsd0614_survey_init);',
    ):
        if token not in surveytext:raise ValueError('RSD0614 omnibus survey/probe guard missing from compiled source: '+token)
    if 'while (1)' in surveytext:raise ValueError('Unbounded while (1) loop found in rsd0614_survey.c')
    if 'smi_write_reg(bus, 0x1322' in surveytext or 'mdio_8367_write_reg(phy_id, 0x1322' in surveytext:raise ValueError('Forbidden RTL8367 chip reset write found in rsd0614_survey.c')
    uartsrc=linux/'include/uapi/linux/serial_reg.h';uarttext=uartsrc.read_text()
    uart_required=(
        re.search(r'#define\s+UART_RX\s+0\b',uarttext) and
        re.search(r'#define\s+UART_TX\s+0\b',uarttext) and
        re.search(r'#define\s+UART_LCR_WLEN7\s+0x02\b',uarttext) and
        re.search(r'#define\s+UART_LCR_WLEN8\s+0x03\b',uarttext) and
        re.search(r'#define\s+UART_IIR_ID\s+0x0e\b',uarttext)
    )
    if not uart_required:raise ValueError('Generic serial_reg.h was unexpectedly changed; RTL8197F mapping must stay in post-0004 DW8250 source')
    dwsrc=linux/'drivers/tty/serial/8250/8250_dw.c';dwtext=dwsrc.read_text()
    if not re.search(r'\bu8\s+last_lcr\s*;',dwtext):raise ValueError('RTL8197F BUSY-replay last_lcr field missing from compiled source')
    if not re.search(r'\bunsigned\s+int\s+is_rtl8197f\s*:\s*1\s*;',dwtext):raise ValueError('RTL8197F is_rtl8197f bitfield missing from compiled source')
    for token in (
        'of_device_is_compatible(np, "realtek,rtl8197f-uart")',
        'p->type = PORT_16550A;',
        'p->flags |= UPF_SKIP_TEST | UPF_FIXED_TYPE;',
        'data->skip_autocfg = true;',
        'd->last_lcr = value;',
        'if (d->is_rtl8197f)',
        'writel(d->last_lcr,',
        'data->last_lcr = p->serial_in(p, UART_LCR);'
    ):
        if token not in dwtext:raise ValueError('RTL8197F post-0004/BUSY-replay semantic missing from compiled source: '+token)
    for token in (
        'static void rtl8197f_diag_irq(',
        'if (!d->is_rtl8197f || d->diag_dumped)',
        'd->diag_total == 512',
        'd->diag_msi++',
        'd->diag_thri++',
        'd->diag_rdi++',
        'd->diag_rlsi++',
        'd->diag_busy++',
        'd->diag_timeout++',
        'iir_lsr = p->serial_in(p, UART_IIR);',
        'iir_msr = p->serial_in(p, UART_IIR);',
        'iir_usr = p->serial_in(p, UART_IIR);',
        'iir_rx = p->serial_in(p, UART_IIR);',
        'printk_deferred(KERN_ERR',
        'rtl8197f-uart-diag:'
    ):
        if token not in dwtext:raise ValueError('RTL8197F bounded IRQ-cause diagnostic missing from compiled source: '+token)
    for token in (
        '#include <linux/of_address.h>',
        'static u32 rtl8197f_read_soc_id(void)',
        'of_find_compatible_node(NULL, NULL, "realtek,rtl819x-sysc")',
        'of_iomap(sysc, 0)',
        'iounmap(base)',
        'of_node_put(sysc)',
        'static int rtl8197f_dl_read(struct uart_8250_port *up)',
        'static void rtl8197f_dl_write(struct uart_8250_port *up, int value)',
        'UART_DLL << p->regshift',
        'UART_DLM << p->regshift',
        'static int rtl8197f_translate_lcr(struct dw8250_data *d, int value)',
        'unsigned int wlen = value & UART_LCR_WLEN8;',
        'value = (value & ~UART_LCR_WLEN8) | (wlen - 2);',
        'value = rtl8197f_translate_lcr(d, value);',
        'u32 soc_id = rtl8197f_read_soc_id();',
        'bool is_non_vg = ((soc_id & 0xFFFFF000U) == 0x8197F000U);',
        'data->is_rtl8197f = true;',
        'data->tx_reg = 9;',
        'data->rx_reg = 9;',
        'data->adjlcr = true;',
        'up->dl_read = rtl8197f_dl_read;',
        'up->dl_write = rtl8197f_dl_write;',
        'data->tx_reg = UART_TX;',
        'data->rx_reg = UART_RX;',
        'data->adjlcr = false;',
        'rtl8197f-uart: soc_id=0x%08x mode=%s tx_reg=%u rx_reg=%u adjlcr=%u\\n',
        'd->diag_total = 0;'
    ):
        if token not in dwtext:raise ValueError('RTL8197F v5.3.9/v5.6.4 SoC-ID dispatch / unhandled-only diag semantic missing from compiled source: '+token)
    if dwtext.count('value = rtl8197f_translate_lcr(d, value);')!=3:
        raise ValueError('Expected pre-write rtl8197f_translate_lcr call in all three dw8250_serial_out paths')
    for forbidden,reason in (
        ('p->flags = UPF_SKIP_TEST| UPF_FIXED_TYPE;','Stale RTL8197F p->flags assignment clobbering UPF_SHARE_IRQ|UPF_FIXED_PORT survived compiled source'),
        ('if(value == UART_LCR_WLEN7 || value == UART_LCR_WLEN8)','Stale whole-value RTL8197F LCR adjustment survived compiled source'),
        ('if (!d->adjlcr || d->diag_dumped)','Stale !d->adjlcr IRQ diagnostic guard survived compiled source'),
    ):
        if forbidden in dwtext:raise ValueError(reason)
    wifidir=linux.parent/'rtl8192cd-rsd0614'
    wifiko=wifidir/'rtl8192cd.ko'
    if not wifiko.is_file():raise ValueError('Missing compiled M3 rtl8192cd.ko: '+str(wifiko))
    sysmap=linux/'System.map'
    if not sysmap.is_file():raise ValueError('Missing System.map for ksymtab verification: '+str(sysmap))
    ksymtab=parse_system_map_ksymtab(sysmap.read_text())
    if len(ksymtab)<500:raise ValueError(f'Unexpectedly small vmlinux __ksymtab ({len(ksymtab)} symbols)')
    ko_info=parse_elf32_le_kmod_info(wifiko.read_bytes())
    missing_syms=sorted(set(ko_info['undef_symbols'])-ksymtab)
    if missing_syms:raise ValueError('Unresolved rtl8192cd.ko symbols missing from vmlinux __ksymtab: '+', '.join(missing_syms))
    for req_def in ('rtl8192cd_proc_init','rtl_giwname','rtl_giwtxpow','rtl8192cd_get_wireless_stats','nat25_handle_frame','wlan_sta_state_notify'):
        if req_def not in ko_info['defined_symbols']:
            raise ValueError('Required v5.7.2 global symbol missing from compiled rtl8192cd.ko: '+req_def)
    if ko_info['bss_bytes']>1536*1024:raise ValueError(f'rtl8192cd.ko .bss too large for 64 MiB RAM: {ko_info["bss_bytes"]} bytes')
    boardsrc=wifidir/'linux6/rtl8192cd_board.c';socsrc=wifidir/'linux6/rtl8197f_soc.c';compatsrc=wifidir/'rtl8197f_linux_compat.h'
    coresrc=wifidir/'linux6/rtl8192cd_core.c';corehsrc=wifidir/'core/core.h';brextsrc=wifidir/'8192cd_br_ext.c';smesrc=wifidir/'8192cd_sme.c'
    coretxsrc=wifidir/'core/8192cd_core_tx.c';corerxsrc=wifidir/'core/8192cd_core_rx.c';cfghsrc=wifidir/'8192cd_cfg.h';osdepsrc=wifidir/'8192cd_osdep.c'
    comapisrc=wifidir/'8192cd_comapi.c';ioctlsrc=wifidir/'8192cd_ioctl.c';procsrc=wifidir/'8192cd_proc.c'
    psksrc=wifidir/'8192cd_psk.c';utilsrc=wifidir/'8192cd_util.c';txsrc=wifidir/'8192cd_tx.c';hdrsrc=wifidir/'8192cd.h';h11src=wifidir/'8192cd_11h.c'
    hw8812src=wifidir/'8812_hw.c';secsrc=wifidir/'8192cd_security.c';halisrsrc=wifidir/'WlanHAL/RTL88XX/Hal88XXIsr.c'
    txdescsrc=wifidir/'WlanHAL/RTL88XX/Hal88XXTxDesc.c';halgensrc=wifidir/'WlanHAL/RTL88XX/Hal88XXGen.c'
    h8814bcfg=wifidir/'WlanHAL/RTL88XX/RTL8814B/Hal8814BCfg.h';h8197ggen=wifidir/'WlanHAL/RTL88XX/RTL8197G/Hal8197GGen.c'
    halfwsrc=wifidir/'WlanHAL/RTL88XX/Hal88XXFirmware.c'
    for p in (boardsrc,socsrc,compatsrc,coresrc,corehsrc,brextsrc,smesrc,coretxsrc,corerxsrc,cfghsrc,osdepsrc,comapisrc,ioctlsrc,procsrc,psksrc,utilsrc,txsrc,hdrsrc,h11src,hw8812src,secsrc,halisrsrc,txdescsrc,halgensrc,h8814bcfg,h8197ggen,halfwsrc):
        if not p.is_file():raise ValueError('Missing compiled M3 Wi-Fi source evidence: '+str(p))
    boardtext=boardsrc.read_text()
    for token in ('get_mtd_device_nm("cfg")','mtd_read(','put_mtd_device(','rockspace,rsd0614','mac_pton(ascii_mac, addr)','keeping fallback'):
        if token not in boardtext:raise ValueError('M3 read-only MTD cfg / MAC fallback missing from compiled rtl8192cd_board.c: '+token)
    for forbidden in ('mtd_write','mtd_erase','mtd_unlock'):
        if forbidden in boardtext:raise ValueError('Forbidden flash write API in compiled rtl8192cd_board.c: '+forbidden)
    soctext=socsrc.read_text()
    for token in ('BIT(29)','0xB8003000','0xB8003004','& ~BIT(29)'):
        if token not in soctext:raise ValueError('M3 WMAC GIMR BIT(29) probe-mask guard missing from compiled rtl8197f_soc.c: '+token)
    if '| BIT(29)' in soctext:raise ValueError('rtl8197f_soc.c must not unmask GIMR BIT(29) before request_irq()')
    coretext=coresrc.read_text(errors='replace')
    for token in ('rtl8192cd_init_one(NULL, NULL, wdev, -1)','rtl8192cd_init_one(NULL, NULL, wdev, vidx)'):
        if token not in coretext:raise ValueError('v5.7.2 VXD/VAP registration missing from compiled rtl8192cd_core.c: '+token)
    if 'br_port_exists(netdev)' not in corehsrc.read_text(errors='replace'):
        raise ValueError('v5.7.2 GET_BR_PORT br_port_exists guard missing from compiled core/core.h')
    if 'i < ADDR_CAM_ENTRY_NUM' not in hdrsrc.read_text(errors='replace'):
        raise ValueError('v5.7.2 ADDR_CAM_ENTRY_NUM bounds guard missing from compiled 8192cd.h')
    brexttext=brextsrc.read_text(errors='replace')
    for token in ('br_port->br->dev->dev_addr','skb_tailroom(skb) < 6','end_option(dhcph->options, opts_len)','get_dhcp_option_bounded','optionptr[i + OPT_LEN]','ulen >= sizeof(udphdr)','priv->scdb_entry = NULL;','f == priv->scdb_entry || !memcmp(priv->scdb_mac','else if (GET_BR_PORT(priv->dev) && memcmp(priv->br_mac, GET_MY_HWADDR, ETH_ALEN))','arp->ar_hln != ETH_ALEN','if (opt_len == 0 || opt_len > (unsigned int)len)'):
        if token not in brexttext:raise ValueError('v5.7.6 NAT2.5 br_mac/tailroom/DHCP/UAF/bounds/scan_tlv fix missing from compiled 8192cd_br_ext.c: '+token)
    corerxtext=corerxsrc.read_text(errors='replace')
    if 'if (!priv->pmib->ethBrExtInfo.nat25_disable &&\n                        !priv->pmib->ethBrExtInfo.nat25sc_disable' not in corerxtext or 'delay_refill_rxdesc(priv);' not in corerxtext or 'phw->rx_infoL[cur_host_idx].pbuf = NULL;' not in corerxtext or '(cur_q->host_idx + cur_q->rxbd_ok_cnt) % cur_q->total_rxbd_num' not in corerxtext:
        raise ValueError('v5.7.6 RX nat25_disable/delay_refill_rxdesc/refill_idx guard missing from compiled core/8192cd_core_rx.c')
    h11text=h11src.read_text(errors='replace')
    for token in ('rsd0614_11h_region(','priv->country_ie_len = 0;'):
        if token not in h11text:raise ValueError('v5.7.4 802.11d/11h regdomain & country_ie_len reset missing from compiled 8192cd_11h.c: '+token)
    if '(priv->pmib->dot11DFSEntry.CAC_enable) &&' not in hw8812src.read_text(errors='replace'):
        raise ValueError('v5.7.5 W8 DFS CSA TXPAUSE guard missing from compiled 8812_hw.c')
    if 'if (pmib->dot11GroupKeysTable.keyInCam)' not in secsrc.read_text(errors='replace'):
        raise ValueError('v5.7.5 W8 group keyInCam guard missing from compiled 8192cd_security.c')
    if 'pHalData->IntArray[8] = 0;' not in halisrsrc.read_text(errors='replace'):
        raise ValueError('v5.7.5 W9 IntArray[8] OOB guard missing from compiled Hal88XXIsr.c')
    smetext=smesrc.read_text(errors='replace')
    for token in ('PROBE_FRAME_SIZE','GET_ROOT(priv)->auto_channel == 1','unsigned int bss_akm_suite = 0;','len >= 18 && (WPA_GET_LE16(p + 8) == 1)','(priv->site_survey->ss_channel == GET_ROOT(priv)->pmib->dot11RFEntry.dot11channel)','priv->pshare->offset_2nd_chan == HT_2NDCH_OFFSET_BELOW','priv->pmib->dot11nConfigEntry.dot11nUse40M = CHANNEL_WIDTH_20;','!priv->ss_req_ongoing && !GET_ROOT(priv)->ss_req_ongoing','priv->pmib->dot11nConfigEntry.dot11nComply160M = 0;','delay_refill_rxdesc(priv);'):
        if token not in smetext:raise ValueError('v5.7.5 WholeFrame/VXD-ACS/PMF-IE/40M-160M-clamp/coexist/RX-refill fix missing from compiled 8192cd_sme.c: '+token)
    if 'priv->ss_req_ongoing == SSFROM_REPEATER_VXD' in smetext and '|| (priv->ss_req_ongoing == SSFROM_REPEATER_VXD)' in smetext:
        raise ValueError('Stale SSFROM_REPEATER_VXD BSSID bypass survived in compiled 8192cd_sme.c')
    psktext=psksrc.read_text(errors='replace')
    for token in ('(my_11w != NO_MGMT_FRAME_PROTECTION) && (priv->pmib->dot11Bss.bss_akm_suite & BIT(AKM_PSK_SHA256))','dec_limit','&& PEER_PMF_CAP && pstat->isPMF','unsigned char decrypted_data[256];','memcpy(kout, tmp2 + 8, keylen - 8);','for (ie_pos = 2U + (unsigned int)decrypted_data[1]; ie_pos + 2U <= plain_len; )','toSetKey = 0;','int is_m3_retry = 0;','if (!is_m3_retry)'):
        if token not in psktext:raise ValueError('v5.7.6 802.11w/PMF/M3-TLV-GTK/KRACK-PN fix missing from compiled 8192cd_psk.c: '+token)
    utiltext=utilsrc.read_text(errors='replace')
    for token in ('ClearADDRCAMHandler(priv, pstat)','pstat->cmn_info.ra_info.curr_tx_bw <= 2'):
        if token not in utiltext:raise ValueError('v5.7.5 STA ADDRCAM(priv, pstat) / query_vht_rate active-BW fix missing from compiled 8192cd_util.c: '+token)
    if 'if (GET_BR_PORT(priv->dev) && memcmp(priv->br_mac, GET_MY_HWADDR, MACADDRLEN)' not in txsrc.read_text(errors='replace'):
        raise ValueError('v5.7.3 routed-WISP GET_BR_PORT guard missing from compiled 8192cd_tx.c')
    coretxtext=coretxsrc.read_text(errors='replace')
    for token in ('LINUX_VERSION_CODE < KERNEL_VERSION(4,5,0)','skb_cloned(skb) && pskb_expand_head(skb, 0, 0, GFP_ATOMIC)','br_port->br->dev->dev_addr','if (!priv->pmib->ethBrExtInfo.nat25_disable || GET_BR_PORT(priv->dev))'):
        if token not in coretxtext:raise ValueError('v5.7.3 sk_pacing / cloned-skb / TX br_mac / WISP DHCP guard missing from compiled 8192cd_core_tx.c: '+token)
    cfgtext=cfghsrc.read_text(errors='replace')
    for token in ('CONFIG_RTL_SHRINK_MEMORY_SIZE','#define NUM_TX_DESC         256','#define MAX_RX_BUF_LEN      2600','(!defined(CONFIG_RTL8192CD_LINUX6_BUS) || (LINUX_VERSION_CODE < KERNEL_VERSION(5, 0, 0)))'):
        if token not in cfgtext:raise ValueError('64 MiB memory shrink / _INCLUDE_PROC_FS_ override missing from compiled 8192cd_cfg.h: '+token)
    osdeptext=osdepsrc.read_text(errors='replace')
    for token in ('GET_CHIP_VER(priv) == VERSION_8814B','!defined(CONFIG_RTL8192CD_LINUX6_BUS)','__raw_readl((void __iomem *)0xB8003000UL) | BIT(29)','(void)REG32(0xB8000064);','SET_NETDEV_DEV(dev, priv->pshare->linux_dev);','u2Byte HIQ_En = 0;','PrepareTXBDHandler(priv) == RT_STATUS_FAILURE','desc_dma_buf_virt_amsdu','dot11RsnIE.rsnielen = 0;','if (IS_ROOT_INTERFACE(priv) && GET_VXD_PRIV(priv))','dot118021xAlgrthm = 0;','netif_carrier_on(dev);','netif_carrier_off(dev);','use_vxd_diff_mac = 1;','skb_queue_purge(&priv->pshare->linux6_rx_delivery);','RTL_W8(TXPAUSE, RTL_R8(TXPAUSE) & ~STOP_BCN);','retry_phw->rx_infoL','for (i = 0; i < ADDR_CAM_ENTRY_NUM; i++)','(GET_CHIP_VER(priv) == VERSION_8814B)) && (errorFlag == 0xffff0000)','if (IS_ROOT_INTERFACE(priv) || !priv->pshare->use_vxd_diff_mac)','CLEAR_ADDR_CAM_USED(priv, priv->interface_addrcam_entry);','ClearADDRCAMHandler(priv, sta);','GET_VXD_PRIV(priv)->interface_addrcam_entry = -1;','priv->pvap_priv[idx]->interface_addrcam_entry = -1;'):
        if token not in osdeptext:raise ValueError('v5.7.6 RTL8814B/WMAC/VXD/VAP/ADDR_CAM/NAPI-close/IRQ/macclone hardening missing from compiled 8192cd_osdep.c: '+token)
    comapitext=comapisrc.read_text(errors='replace')
    for token in ('#include <linux/vmalloc.h>','int rtl_giwname(','int rtl_giwtxpow(','struct iw_statistics *rtl8192cd_get_wireless_stats(','iter++ < NUM_STAT','(ie_len >= 6)','(ie_len >= 2)','vmalloc(MAX_CONFIG_FILE_SIZE)','vfree(mem_ptr);','range->freq[i].i = priv->available_chnl[i];','VHT_MCS_DATA_RATE','pstat_sta->cmn_info.ra_info.curr_tx_bw <= 2','use_sta_rate = 1;','IW_ENCODE_NOKEY','erq->length = 16;','memset(key, 0, 16);','WLAN_HDR_A3_LEN + _TIMESTAMP_','bss_backup','IW_QUAL_DBM','if (!priv->site_survey)','scnprintf('):
        if token not in comapitext:raise ValueError('v5.7.3 WEXT handler/scan/stats/vmalloc fix missing from compiled 8192cd_comapi.c: '+token)
    ioctltext=ioctlsrc.read_text(errors='replace')
    for token in ('(iw_handler) rtl_giwname,','(iw_handler) rtl_giwtxpow,','.get_wireless_stats = rtl8192cd_get_wireless_stats,','priv->vap_init_seq >= 0','!priv->site_survey || !IS_DRV_OPEN(priv)'):
        if token not in ioctltext:raise ValueError('v5.7.3 WEXT ioctl/VAP/scan guard missing from compiled 8192cd_ioctl.c: '+token)
    proctext=procsrc.read_text(errors='replace')
    for token in ('count ? (sum / (int)count) : 0','proc_mkdir_mode(dev->name, 0500, NULL)','"<redacted>"','#if 0 && defined(RTLWIFINIC_GPIO_CONTROL)','pstat->cmn_info.ra_info.ramask','char kbuf[64];'):
        if token not in proctext:raise ValueError('v5.7.5 procfs permission/redaction/ramask/GPIO/copy_from_user guard missing from compiled 8192cd_proc.c: '+token)
    if '#define TX_HIQ_NUM_8814B                20' not in h8814bcfg.read_text(errors='replace'):
        raise ValueError('RTL8814B 20-HIQ alignment missing from compiled Hal8814BCfg.h')
    txdesctext=txdescsrc.read_text(errors='replace')
    for token in ('coherent_tx ? coherent_bd','HCI_TX_DMA_QUEUE_HI0_V2','REG_HI16Q_TXBD_DESA_L','rsd0614_amsdu_txbd_dma','IE0_SET_TX_DESC_DATARATE(IE0_head, 4)','alloc_desc_bcn_addr'):
        if token not in txdesctext:raise ValueError('v5.6.4 RTL8814B/8197G TXBD/AMSDU/BCN fix missing from compiled Hal88XXTxDesc.c: '+token)
    halgentext=halgensrc.read_text(errors='replace')
    for token in ('Adapter->pshare->InterruptMaskExt = _GET_HAL_DATA(Adapter)->IntMask[1];','REG_P0HI16Q_HI17Q_TXBD_NUM','HCI_TX_DMA_QUEUE_CMD_V2','tmp1byte = HAL_RTL_R8(REG_AUTO_LLT_V1) | BIT0;','is_MAC_v4','BIT__ADDRCAM_ADDR((camIdx*8)+i)','HAL_IS_VXD_INTERFACE(Adapter)','HAL_RTL_R8(REG_SUB_BCN_SPACE)','HAL_RTL_R8(REG_FWHW_TXQ_CTRL + 2) & ~BIT6','if (priv->assoc_num <= 1 && IS_DRV_OPEN(priv) && (s4Byte)priv->interface_addrcam_entry < 0)','Adapter->interface_addrcam_entry = -1;','Adapter->pvxd_priv->interface_addrcam_entry = -1;','Adapter->pvap_priv[i]->interface_addrcam_entry = -1;'):
        if token not in halgentext:raise ValueError('v5.7.6 Hal88XXGen TXBD/LLT/IMR/StopMBSSID/VXD-CAM/8197G fix missing from compiled Hal88XXGen.c: '+token)
    h8197gtext=h8197ggen.read_text(errors='replace')
    for token in ('MappingTxQueue88XX;','CAMProgramEntry88XX_V1;'):
        if token not in h8197gtext:raise ValueError('v5.6.4 RTL8197G 15-queue / WPA2 CAM v1 fix missing from compiled Hal8197GGen.c: '+token)
    if 'wait_cnt = 0;' not in halfwsrc.read_text(errors='replace'):
        raise ValueError('v5.6.4 DownloadRsvdPage88XX wait_cnt reset missing from compiled Hal88XXFirmware.c')
    iwpatch=tree/'package/network/utils/iwinfo/patches/999-rsd0614-wext-rtl8192cd-compat.patch'
    if not iwpatch.is_file():raise ValueError('Missing staged libiwinfo WEXT compat patch: '+str(iwpatch))
    iwpatchtext=iwpatch.read_text(errors='replace')
    for token in ('wext_resolve_ifname','wext_parse_rtl_sta_info_file','wext_parse_rtl_mib_auth_file','wext_parse_rtl_link_time','c->auth_suites = IWINFO_KMGMT_PSK;','wext_strip_vif_suffix','.htmode','.survey','.lookup_phy','if (len < 2)','buflen >= 0xFFFF','"SAE"','"OWE"','"expired_time:"'):
        if token not in iwpatchtext:raise ValueError('Missing v5.7.3 iwinfo WEXT compat/OOB token: '+token)
    rpcdpatch=tree/'package/system/rpcd/patches/999-rsd0614-wext-iwinfo.patch'
    if not rpcdpatch.is_file():raise ValueError('Missing staged rpcd wext iwinfo patch: '+str(rpcdpatch))
    rpcdtext=rpcdpatch.read_text(errors='replace')
    for token in ('"wext"','rpc_iwinfo_close();','!iw->survey(ifname, res, &len)'):
        if token not in rpcdtext:raise ValueError('Missing v5.7.3 rpcd iwinfo token: '+token)
    text=Path(log).read_text(errors='replace')
    boards=re.findall(r'BOARD="([^"]+)"[^\n]*SUBTARGET="rtl8197f"',text)
    if not boards or any(b!='RSD0614' for b in boards):raise ValueError('Loader BOARD not exclusively RSD0614: '+repr(boards))
    manifest=[]
    for name,rel in [('kernel.config','.config'),('System.map','System.map'),('vmlinux','vmlinux'),('vmlinux-initramfs.elf','../vmlinux-initramfs.elf'),('vmlinux-initramfs.debug','../vmlinux-initramfs.debug'),('spi-nor.c','drivers/mtd/spi-nor/spi-nor.c'),('spi-sheipa.c','drivers/spi/spi-sheipa.c'),('irq.c','arch/mips/realtek/irq.c'),('rsd0614_survey.c','arch/mips/realtek/rsd0614_survey.c'),('rtl819x-eth.c','drivers/net/ethernet/rtl819x/rtl819x-eth.c'),('rtl819x_swnic.c','drivers/net/ethernet/rtl819x/rtl819x_swnic.c'),('rtl819x_regs.h','drivers/net/ethernet/rtl819x/rtl819x_regs.h'),('rtl8367b.c','drivers/net/phy/rtl8367b.c'),('pci-realtek.c','arch/mips/pci/pci-realtek.c'),('serial_reg.h','include/uapi/linux/serial_reg.h'),('8250_dw.c','drivers/tty/serial/8250/8250_dw.c'),('rtl8192cd_board.c','../rtl8192cd-rsd0614/linux6/rtl8192cd_board.c'),('rtl8197f_soc.c','../rtl8192cd-rsd0614/linux6/rtl8197f_soc.c'),('rtl8197f_linux_compat.h','../rtl8192cd-rsd0614/rtl8197f_linux_compat.h'),('8192cd_core_tx.c','../rtl8192cd-rsd0614/core/8192cd_core_tx.c'),('8192cd_cfg.h','../rtl8192cd-rsd0614/8192cd_cfg.h')]:
        path=linux/rel
        if not path.is_file():raise ValueError('Missing build evidence: '+str(path))
        shutil.copyfile(path,dest/name)
        manifest.append({'name':name,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    provenance={'port_input_fingerprint':port_fingerprint,'project_commit':project_commit,'builder_image_id':builder_image_id}
    kmod_audit={'vmlinux_ksymtab_count':len(ksymtab),'rtl8192cd_undef_symbol_count':len(ko_info['undef_symbols']),'rtl8192cd_missing_symbols':missing_syms,'rtl8192cd_bss_bytes':ko_info['bss_bytes'],'rtl8192cd_has_proc_init':'rtl8192cd_proc_init' in ko_info['defined_symbols'],'rtl8192cd_has_giwname':'rtl_giwname' in ko_info['defined_symbols'],'rtl8192cd_has_giwtxpow':'rtl_giwtxpow' in ko_info['defined_symbols'],'rtl8192cd_has_wstats':'rtl8192cd_get_wireless_stats' in ko_info['defined_symbols'],'rtl8192cd_has_nat25':'nat25_handle_frame' in ko_info['defined_symbols'],'rtl8192cd_has_sta_notify':'wlan_sta_state_notify' in ko_info['defined_symbols']}
    (dest/'manifest.json').write_text(json.dumps({'files':manifest,'loader_board_values':boards,'provenance':provenance,'kmod_symbol_audit':kmod_audit},indent=2)+'\n')
    print(f"GENERATED_KERNEL_CONFIG_AND_SOURCE: PASS; rtl8192cd_undef={len(ko_info['undef_symbols'])} missing=0 bss={ko_info['bss_bytes']}B proc_init=1 giwname=1 giwtxpow=1 wstats=1 nat25=1 sta_notify=1; hardware execution remains unverified")

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('tree');p.add_argument('out');p.add_argument('--log',required=True);p.add_argument('--port-fingerprint',default='NOT_RECORDED');p.add_argument('--project-commit',default='NOT_AVAILABLE');p.add_argument('--builder-image-id',default='NOT_RECORDED');a=p.parse_args()
    try:export(a.tree,a.out,a.log,port_fingerprint=a.port_fingerprint,project_commit=a.project_commit,builder_image_id=a.builder_image_id)
    except (OSError,ValueError) as e:raise SystemExit('BUILD_EVIDENCE: FAIL: '+str(e))
