"""Parser/source regressions only. Synthetic fixtures never count as a hardware test."""
from pathlib import Path
import hashlib,json,lzma,os,re,shutil,struct,subprocess,tempfile,unittest
import deep_audit as da
import harden_source as hs
ROOT=Path(__file__).resolve().parent

UART_PATCH_STACK=(
    ROOT/'fixtures/openwrt-realtek/0004-rtl8197f-dw-uart.patch',
    ROOT/'patches'/hs.UART_PATCH_NAME,
    ROOT/'patches'/hs.UART_DIAG_PATCH_NAME,
    ROOT/'patches'/hs.UART_FIX_PATCH_NAME,
)

def build_patched_dw8250():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);rel='drivers/tty/serial/8250/8250_dw.c'
        src=ROOT/'fixtures/linux-4.14.187'/rel;dst=root/rel
        dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(src.read_bytes())
        for patch in UART_PATCH_STACK:
            r=subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(patch)],cwd=td,text=True,capture_output=True)
            if r.returncode!=0:
                raise RuntimeError(f'Patch {patch.name} failed:\n{r.stdout}{r.stderr}')
        return dst.read_bytes()

REALTEK_MAKEFILE_FIXTURE=(
    '\n\nobj-y\t:= prom.o setup.o irq.o gpio.o\n\n'
    'obj-$(CONFIG_SOC_RTL8197D) += rtl819x-timer.o\n'
    'obj-$(CONFIG_SOC_RTL8196E) += rtl819x-timer.o\n'
)

def build_patched_survey():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);mk=root/'arch/mips/realtek/Makefile'
        mk.parent.mkdir(parents=True,exist_ok=True);mk.write_text(REALTEK_MAKEFILE_FIXTURE)
        patch=ROOT/'patches'/hs.SURVEY_PATCH_NAME
        r=subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(patch)],cwd=td,text=True,capture_output=True)
        if r.returncode!=0:
            raise RuntimeError(f'Patch {patch.name} failed:\n{r.stdout}{r.stderr}')
        return mk.read_text(),(root/'arch/mips/realtek/rsd0614_survey.c').read_bytes()

SURVEY_SIM_C = r"""#define RSD0614_SURVEY_SIM 1
#include <assert.h>
#include <ctype.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int64_t loff_t;
typedef long ssize_t;

#define __init
#define __user
#define THIS_MODULE ((void *)0)
#define BIT(nr) (1UL << (nr))
#define EINVAL 22
#define EBUSY 16
#define EFAULT 14
#define ENODEV 19
#define ETIMEDOUT 110

#define REALTEK_SR_REG_ID 0x00
#define REALTEK_SR_REG_BOOTSTRAP 0x08
#define REALTEK_SR_CLKMANAGE 0x10
#define REALTEK_SR_PCIE_PHY0 0x50
#define REALTEK_SR_WLAN_EN 0x64
#define REALTEK_SR_WLAN_EN_ALL 0x1f
#define REALTEK_SR_MDIORST 0x100
#define REALTEK_SR_BS_40MHZ BIT(24)

static int g_sim_eth0_active = 0;
static int g_sim_wlan0_active = 0;
static int g_sim_wlan1_active = 0;
static int g_sim_pcie0_enumerated = 0;
static int g_mdio_08_writes = 0;
static bool rsd0614_sim_netdev_active(const char *ifname) {
    if (strcmp(ifname, "eth0") == 0) return g_sim_eth0_active != 0;
    if (strcmp(ifname, "wlan0") == 0) return g_sim_wlan0_active != 0;
    if (strcmp(ifname, "wlan1") == 0) return g_sim_wlan1_active != 0;
    return false;
}
static bool rsd0614_sim_pcie0_enumerated(void) { return g_sim_pcie0_enumerated != 0; }
static void *_sys_membase = (void *)1;

struct mutex { int locked; };
#define DEFINE_MUTEX(name) struct mutex name = { 0 }
static inline void mutex_lock(struct mutex *m) { assert(!m->locked); m->locked = 1; }
static inline void mutex_unlock(struct mutex *m) { assert(m->locked); m->locked = 0; }

typedef struct { int dummy; } spinlock_t;
#define DEFINE_SPINLOCK(name) spinlock_t name = { 0 }
#define spin_lock_irqsave(l, f) do { (void)(l); (f) = 0; } while (0)
#define spin_unlock_irqrestore(l, f) do { (void)(l); (void)(f); } while (0)

static inline void udelay(unsigned long u) { (void)u; }
static inline void msleep(unsigned int m) { (void)m; }
static inline void usleep_range(unsigned long a, unsigned long b) { (void)a; (void)b; }
static inline void pr_info(const char *fmt, ...) { (void)fmt; }
static inline void pr_warn(const char *fmt, ...) { (void)fmt; }

static inline int scnprintf(char *buf, size_t size, const char *fmt, ...) {
    va_list ap;
    int n;
    va_start(ap, fmt);
    n = vsnprintf(buf, size, fmt, ap);
    va_end(ap);
    return (n < 0) ? 0 : ((size_t)n >= size ? (int)(size - 1) : n);
}

static inline char *strim(char *s) {
    size_t size = strlen(s);
    char *end;
    if (!size) return s;
    end = s + size - 1;
    while (end >= s && isspace((unsigned char)*end)) end--;
    *(end + 1) = '\0';
    while (*s && isspace((unsigned char)*s)) s++;
    return s;
}

struct seq_file { char buf[32768]; size_t len; };
static inline void seq_printf(struct seq_file *m, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    m->len += (size_t)vsnprintf(m->buf + m->len, sizeof(m->buf) - m->len, fmt, ap);
    va_end(ap);
}
static inline void seq_puts(struct seq_file *m, const char *s) {
    seq_printf(m, "%s", s);
}

struct inode { int dummy; };
struct file { void *private_data; };
struct proc_dir_entry { const char *name; int mode; const void *fops; };
struct file_operations {
    void *owner;
    int (*open)(struct inode *, struct file *);
    ssize_t (*read)(struct file *, char *, size_t, loff_t *);
    ssize_t (*write)(struct file *, const char *, size_t, loff_t *);
    loff_t (*llseek)(struct file *, loff_t, int);
    int (*release)(struct inode *, struct file *);
};
static ssize_t seq_read(struct file *f, char *b, size_t c, loff_t *p) { (void)f; (void)b; (void)c; (void)p; return 0; }
static loff_t seq_lseek(struct file *f, loff_t o, int w) { (void)f; (void)o; (void)w; return 0; }
static int single_release(struct inode *i, struct file *f) { (void)i; (void)f; return 0; }
static int single_open(struct file *f, int (*show)(struct seq_file *, void *), void *d) { (void)f; (void)show; (void)d; return 0; }
static inline unsigned long copy_from_user(void *to, const void *from, unsigned long n) { memcpy(to, from, n); return 0; }

static bool g_is_rsd0614 = true;
static inline bool of_machine_is_compatible(const char *c) {
    return g_is_rsd0614 && strcmp(c, "rockspace,rsd0614") == 0;
}

static struct proc_dir_entry g_proc_entries[4];
static int g_proc_count;
static inline struct proc_dir_entry *proc_create(const char *name, int mode, void *parent, const struct file_operations *fops) {
    (void)parent;
    g_proc_entries[g_proc_count].name = name;
    g_proc_entries[g_proc_count].mode = mode;
    g_proc_entries[g_proc_count].fops = fops;
    return &g_proc_entries[g_proc_count++];
}
#define late_initcall(fn)

/* Simulated MMIO state */
static u32 g_sysc[0x80];
static u32 g_pinmux[0x20];
static u32 g_memc[0x08];
static u32 g_gicr[0x10];
static u32 g_gpio[0x10];
static u32 g_cpu_iface[0x40];
static u32 g_wmac[0x80];
static u32 g_pcie_rc[0x200];
static u32 g_pcie_ext[0x10];
static u32 g_pcie_ep[0x20];
static int g_write_count;
static int g_swcore_reads;
static int g_pefgh_writes;
static int g_ep_cfg_reads;
static int g_mdio_0f_writes;

/* Switch bus simulation controls */
static int g_mdio_8367_enabled;
static u32 g_mdciosr = 0xffffU;
static u16 g_mdio_ind_addr;
static int g_c2c3_ack;
static int g_g7h0_ack;
static unsigned int g_smi_rx_clk;
static unsigned int g_smi_byte_toggle;

static u32 sim_smi_drive_sda(u32 raw_dat, u32 sda_bit) {
    u8 resp;
    unsigned int idx;
    u32 bit;
    if (g_smi_rx_clk == 0U)
        return raw_dat | sda_bit;
    resp = (g_smi_byte_toggle & 1U) ? 0x63U : 0x67U;
    idx = (g_smi_rx_clk <= 8U) ? (g_smi_rx_clk - 1U) : 0U;
    bit = (resp >> (7U - idx)) & 1U;
    if (bit)
        return raw_dat | sda_bit;
    return raw_dat & ~sda_bit;
}

static u32 rsd0614_kseg1_r32(u32 addr) {
    if (addr >= 0xB8000000U && addr < 0xB8000200U) return g_sysc[(addr - 0xB8000000U) >> 2];
    if (addr >= 0xB8000800U && addr < 0xB8000880U) return g_pinmux[(addr - 0xB8000800U) >> 2];
    if (addr >= 0xB8001000U && addr < 0xB8001020U) return g_memc[(addr - 0xB8001000U) >> 2];
    if (addr >= 0xB8003000U && addr < 0xB8003040U) return g_gicr[(addr - 0xB8003000U) >> 2];
    if (addr >= 0xB8003500U && addr < 0xB8003540U) {
        u32 v = g_gpio[(addr - 0xB8003500U) >> 2];
        if (addr == 0xB800350CU && !(g_gpio[0x08 >> 2] & (1U << 19))) {
            if (g_c2c3_ack &&
                ((g_pinmux[0x08 >> 2] & 0x00000ff0U) == 0x00000660U) &&
                ((g_gpio[0x00 >> 2] & ((1U << 18) | (1U << 19))) == 0U))
                return sim_smi_drive_sda(v, 1U << 19);
            return v | (1U << 19);
        }
        if (addr == 0xB8003528U && !(g_gpio[0x24 >> 2] & (1U << 24))) {
            if (g_g7h0_ack && ((g_gpio[0x1C >> 2] & ((1U << 23) | (1U << 24))) == 0U))
                return sim_smi_drive_sda(v, 1U << 24);
            return v | (1U << 24);
        }
        return v;
    }
    if (addr >= 0xB8010000U && addr < 0xB8010100U) { g_swcore_reads++; return g_cpu_iface[(addr - 0xB8010000U) >> 2]; }
    if (addr >= 0xB8640000U && addr < 0xB8640200U) return g_wmac[(addr - 0xB8640000U) >> 2];
    if (addr >= 0xB8B00000U && addr < 0xB8B00800U) return g_pcie_rc[(addr - 0xB8B00000U) >> 2];
    if (addr >= 0xB8B01000U && addr < 0xB8B01040U) return g_pcie_ext[(addr - 0xB8B01000U) >> 2];
    if (addr >= 0xB8B10000U && addr < 0xB8B10080U) { g_ep_cfg_reads++; return g_pcie_ep[(addr - 0xB8B10000U) >> 2]; }
    if (addr == 0xBB804008U) { g_swcore_reads++; return g_mdciosr; }
    if (addr == 0xBB804104U) { g_swcore_reads++; return 0x16972039U; }
    if (addr >= 0xBB800000U && addr < 0xBB806000U) { g_swcore_reads++; return 0x12345678U; }
    assert(!"unexpected KSEG1 read address");
    return 0;
}

static void rsd0614_kseg1_w32(u32 val, u32 addr) {
    g_write_count++;
    if (addr >= 0xB8000000U && addr < 0xB8000200U) { g_sysc[(addr - 0xB8000000U) >> 2] = val; return; }
    if (addr >= 0xB8000800U && addr < 0xB8000880U) { g_pinmux[(addr - 0xB8000800U) >> 2] = val; return; }
    if (addr >= 0xB8003000U && addr < 0xB8003040U) { g_gicr[(addr - 0xB8003000U) >> 2] = val; return; }
    if (addr >= 0xB8003500U && addr < 0xB8003540U) {
        u32 prev = g_gpio[(addr - 0xB8003500U) >> 2];
        if (addr >= 0xB800351CU) {
            g_pefgh_writes++;
            /* Assert PH2 (bit 26 = RTL8367 hardware RESET#) is NEVER disturbed! */
            assert((val & (1U << 26)) == (prev & (1U << 26)));
        }
        if (addr == 0xB8003508U && (prev & (1U << 19)) && !(val & (1U << 19))) {
            g_smi_rx_clk = 0;
        } else if (addr == 0xB800350CU && !(g_gpio[0x08 >> 2] & (1U << 19)) &&
                   !(prev & (1U << 18)) && (val & (1U << 18))) {
            g_smi_rx_clk++;
            if (g_smi_rx_clk == 8U) g_smi_byte_toggle++;
        }
        if (addr == 0xB8003524U && (prev & (1U << 24)) && !(val & (1U << 24))) {
            g_smi_rx_clk = 0;
        } else if (addr == 0xB8003528U && !(g_gpio[0x24 >> 2] & (1U << 24)) &&
                   !(prev & (1U << 23)) && (val & (1U << 23))) {
            g_smi_rx_clk++;
            if (g_smi_rx_clk == 8U) g_smi_byte_toggle++;
        }
        g_gpio[(addr - 0xB8003500U) >> 2] = val;
        return;
    }
    if (addr >= 0xB8B01000U && addr < 0xB8B01040U) {
        if (addr == 0xB8B01000U && (((val >> 8) & 0x1fU) == 0x0fU))
            g_mdio_0f_writes++;
        if (addr == 0xB8B01000U && (((val >> 8) & 0x1fU) == 0x08U) && ((val >> 16) == 0x3101U))
            g_mdio_08_writes++;
        g_pcie_ext[(addr - 0xB8B01000U) >> 2] = val;
        return;
    }
    if (addr == 0xBB804004U) {
        u32 phy = (val >> 24) & 0x1fU;
        u32 reg = (val >> 16) & 0x1fU;
        u16 data = (u16)(val & 0xffffU);
        if (val & BIT(31)) {
            if (g_mdio_8367_enabled && phy == 0U && reg == 23U)
                g_mdio_ind_addr = data;
            g_mdciosr = 0U;
        } else if (g_mdio_8367_enabled && phy == 0U) {
            if (reg == 2U) g_mdciosr = 0x001cU;
            else if (reg == 3U) g_mdciosr = 0xc942U;
            else if (reg == 25U) g_mdciosr = (g_mdio_ind_addr == 0x1300U) ? 0x6367U : 0x0001U;
            else g_mdciosr = 0xffffU;
        } else {
            g_mdciosr = 0xffffU;
        }
        return;
    }
    assert(!"unexpected KSEG1 write address");
}

#define sr_r32(reg) rsd0614_kseg1_r32(0xB8000000U + (u32)(reg))
#define sr_w32(val, reg) rsd0614_kseg1_w32((u32)(val), 0xB8000000U + (u32)(reg))

#include "arch/mips/realtek/rsd0614_survey.c"

int main(void) {
    struct seq_file seq;
    struct file dummy_file = { 0 };
    loff_t pos = 0;

    /* 1. Verify init registers exact 0400 (root-only read-only) and 0600 proc nodes */
    assert(rsd0614_survey_init() == 0);
    assert(g_proc_count == 2);
    assert(strcmp(g_proc_entries[0].name, "rsd0614_hw_survey") == 0);
    assert(g_proc_entries[0].mode == 0400);
    assert(((const struct file_operations *)g_proc_entries[0].fops)->write == NULL);
    assert(strcmp(g_proc_entries[1].name, "rsd0614_probe") == 0);
    assert(g_proc_entries[1].mode == 0600);
    assert(g_write_count == 0);

    /* 2. Passive survey with CLKMANAGE bit 11 OFF: zero writes, zero SWCORE reads */
    g_sysc[0x00 >> 2] = 0x81970001U;
    g_sysc[0x08 >> 2] = 0x41258ee0U;
    g_sysc[0x10 >> 2] = 0x80003000U; /* bit 11 clear */
    memset(&seq, 0, sizeof(seq));
    g_swcore_reads = 0;
    assert(rsd0614_hw_survey_show(&seq, NULL) == 0);
    assert(g_write_count == 0);
    assert(g_swcore_reads == 0);
    assert(strstr(seq.buf, "BOOTSTRAP_DECODE_XTAL_MHZ=40\n") != NULL);
    assert(strstr(seq.buf, "BOOTSTRAP_DECODE_CPU_MHZ=1000\n") != NULL);
    assert(strstr(seq.buf, "BOOTSTRAP_DECODE_DDR2_533=1\n") != NULL);
    assert(strstr(seq.buf, "SWCORE_SKIPPED=clkmanage_bit11_off\n") != NULL);

    /* 3. Passive survey with CLKMANAGE bit 11 ON: reads SWCORE, still zero writes */
    g_sysc[0x10 >> 2] = 0x80003800U;
    memset(&seq, 0, sizeof(seq));
    assert(rsd0614_hw_survey_show(&seq, NULL) == 0);
    assert(g_write_count == 0);
    assert(g_swcore_reads > 0);
    assert(strstr(seq.buf, "SWCORE_PITCR=0x12345678\n") != NULL);

    /* 4. Reject arbitrary inputs with -EINVAL while allowing trailing/split whitespace no-ops */
    assert(rsd0614_probe_write(&dummy_file, "reset\n", 6, &pos) == -EINVAL);
    assert(rsd0614_probe_write(&dummy_file, "pcie1\n", 6, &pos) == -EINVAL);
    assert(rsd0614_probe_write(&dummy_file, "", 0, &pos) == -EINVAL);
    assert(rsd0614_probe_write(&dummy_file, "\n", 1, &pos) == 1);
    assert(rsd0614_probe_write(&dummy_file, "  \n", 3, &pos) == 3);
    assert(g_write_count == 0);

    /* 5. SMI probe via SWCORE Clause-22 MDIO (phy 0): zero GPIO/pinmux touches */
    g_mdio_8367_enabled = 1;
    g_c2c3_ack = 0;
    g_g7h0_ack = 0;
    g_pinmux[0x08 >> 2] = 0x00000000U;
    g_gpio[0x00 >> 2] = 0xffffffffU;
    g_gpio[0x1C >> 2] = 0xf83fffa5U;
    g_gpio[0x24 >> 2] = 0x0640004aU; /* bit 26 (PH2) output */
    g_gpio[0x28 >> 2] = 0x05c00013U; /* bit 26 (PH2) HIGH */
    g_pefgh_writes = 0;
    assert(rsd0614_probe_write(&dummy_file, "smi", 3, &pos) == 3);
    assert(rsd0614_probe_write(&dummy_file, "\n", 1, &pos) == 1);
    assert(strcmp(g_smi_res.status, "ok") == 0);
    assert(strcmp(g_smi_res.bus_used, "mdio_phy0") == 0);
    assert(g_smi_res.chip_num == 0x6367U);
    assert(g_pefgh_writes == 0);
    assert(g_pinmux[0x08 >> 2] == 0x00000000U);
    assert(g_gpio[0x00 >> 2] == 0xffffffffU);

    /* 6. SMI probe via muxed PABCD 18/19 (starting from SEL2=0x0, CNR=0xffffffff):
     *    temporarily muxes 0x660 and restores SEL2, CNR, DIR, DAT 100%, zero PEFGH touches */
    g_mdio_8367_enabled = 0;
    g_c2c3_ack = 1;
    g_g7h0_ack = 0;
    g_smi_byte_toggle = 0;
    g_pinmux[0x08 >> 2] = 0x00000000U;
    g_gpio[0x00 >> 2] = 0xffffffffU;
    g_gpio[0x08 >> 2] = 0xAAAA5555U; /* orig PABCD_DIR */
    g_gpio[0x0C >> 2] = 0x5555AAAAU; /* orig PABCD_DAT */
    g_pefgh_writes = 0;
    assert(rsd0614_probe_write(&dummy_file, "smi\n", 4, &pos) == 4);
    assert(strcmp(g_smi_res.status, "ok") == 0);
    assert(strcmp(g_smi_res.bus_used, "smi_pabcd_18_19_muxed") == 0);
    assert(g_smi_res.chip_num == 0x6367U);
    assert(g_pefgh_writes == 0);
    assert(g_pinmux[0x08 >> 2] == 0x00000000U);
    assert(g_gpio[0x00 >> 2] == 0xffffffffU);
    assert(g_gpio[0x08 >> 2] == 0xAAAA5555U);
    assert(g_gpio[0x0C >> 2] == 0x5555AAAAU);

    /* 7. SMI probe via PEFGH 23/24 (G7/H0): never disturbs PH2 (bit 26), restores DIR & DAT */
    g_mdio_8367_enabled = 0;
    g_c2c3_ack = 0;
    g_g7h0_ack = 1;
    g_smi_byte_toggle = 0;
    g_gpio[0x1C >> 2] = 0xf83fffa5U; /* bits 23..24 CNR == 0 */
    g_gpio[0x24 >> 2] = 0x0640004aU; /* orig PEFGH_DIR (bit 26 = 1) */
    g_gpio[0x28 >> 2] = 0x05c00013U; /* orig PEFGH_DAT (bit 26 = 1) */
    assert(rsd0614_probe_write(&dummy_file, "smi", 3, &pos) == 3);
    assert(strcmp(g_smi_res.status, "ok") == 0);
    assert(strcmp(g_smi_res.bus_used, "smi_pefgh_23_24") == 0);
    assert(g_smi_res.chip_num == 0x6367U);
    assert(g_gpio[0x24 >> 2] == 0x0640004aU);
    assert(g_gpio[0x28 >> 2] == 0x05c00013U);

    /* 8. WMAC probe: saves/restores SR+0x64 and keeps GIMR BIT(29) masked */
    g_sysc[0x64 >> 2] = 0x00000000U;
    g_gicr[0x00 >> 2] = BIT(29); /* even if accidentally set, probe masks it */
    g_wmac[0x00 >> 2] = 0x12345678U;
    g_wmac[0xF0 >> 2] = 0x00002000U; /* cut = 2 */
    g_wmac[0xFC >> 2] = 0x0000000EU; /* hal_type = 14 */
    assert(rsd0614_probe_write(&dummy_file, "wmac", 4, &pos) == 4);
    assert(rsd0614_probe_write(&dummy_file, "\n", 1, &pos) == 1);
    assert(strcmp(g_wmac_res.status, "ok") == 0);
    assert(g_sysc[0x64 >> 2] == 0x00000000U);
    assert((g_gicr[0x00 >> 2] & BIT(29)) == 0U);
    assert(g_wmac_res.cut_ver == 2U && g_wmac_res.hal_type_id == 14U);

    /* 9. PCIe0 probe with LTSSM != 0x11: NEVER reads 0xB8B10000! */
    g_pcie_rc[0x728 >> 2] = 0x00000002U;
    g_ep_cfg_reads = 0;
    g_mdio_0f_writes = 0;
    assert(rsd0614_probe_write(&dummy_file, "pcie0\n", 6, &pos) == 6);
    assert(strcmp(g_pcie0_res.status, "link_down") == 0);
    assert(g_ep_cfg_reads == 0);
    assert(g_mdio_0f_writes == 1); /* 40 MHz MDIO table selected */

    /* 10. PCIe0 probe with LTSSM == 0x11: reads 10ec:b814 cleanly, restores pre-set GIMR BIT(21), writes VG MDIO 0x08=0x3101 */
    g_sysc[0x00 >> 2] = 0x81970001U; /* RTL8197FH-VG */
    g_gicr[0x00 >> 2] = BIT(21);
    g_mdio_08_writes = 0;
    g_pcie_rc[0x728 >> 2] = 0x00000011U;
    g_pcie_rc[0x000 >> 2] = 0x819710ecU;
    g_pcie_ep[0x000 >> 2] = 0xb81410ecU;
    g_pcie_ep[0x008 >> 2] = 0x02800000U;
    g_pcie_ep[0x02C >> 2] = 0xb81410ecU;
    assert(rsd0614_probe_write(&dummy_file, "pcie0", 5, &pos) == 5);
    assert(strcmp(g_pcie0_res.status, "link_up") == 0);
    assert(g_ep_cfg_reads == 3);
    assert((g_pcie0_res.ep_id & 0xffffU) == 0x10ecU);
    assert(((g_pcie0_res.ep_id >> 16) & 0xffffU) == 0xb814U);
    assert((g_gicr[0x00 >> 2] & BIT(21)) == BIT(21));
    assert(g_mdio_08_writes == 1);

    /* 11. K14/K16: -EBUSY guards for active eth0 (smi), wlan1 (wmac), and live PCI-enumerated pcie0 (even when wlan0 absent!) */
    g_sim_eth0_active = 1;
    assert(rsd0614_probe_write(&dummy_file, "smi", 3, &pos) == -EBUSY);
    g_sim_eth0_active = 0;
    g_sim_wlan1_active = 1;
    assert(rsd0614_probe_write(&dummy_file, "wmac", 4, &pos) == -EBUSY);
    g_sim_wlan1_active = 0;
    g_sim_wlan0_active = 0;
    g_sim_pcie0_enumerated = 1;
    assert(rsd0614_probe_write(&dummy_file, "pcie0", 5, &pos) == -EBUSY);
    g_sim_pcie0_enumerated = 0;

    return 0;
}
"""

DW8250_SIM_STUB_H = r"""#ifndef STUB_COMMON_H
#define STUB_COMMON_H
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint64_t u64;
typedef unsigned long resource_size_t;

#define __iomem
#define BIT(nr) (1UL << (nr))
#define EINVAL 22
#define ENOMEM 12
#define ENOENT 2
#define EPROBE_DEFER 517
#define GFP_KERNEL 0
#define KERN_ERR "<3>"

#define IS_ERR(p) ((uintptr_t)(p) >= (uintptr_t)-4095UL)
#define PTR_ERR(p) ((long)(intptr_t)(p))
#define ERR_PTR(e) ((void *)(intptr_t)(e))
#define IS_ERR_OR_NULL(p) (!(p) || IS_ERR(p))
#define container_of(ptr, type, member) ((type *)((char *)(ptr) - offsetof(type, member)))

struct spinlock { int dummy; };
typedef struct spinlock spinlock_t;
#define spin_lock_init(l) do { (l)->dummy = 0; } while (0)
#define spin_lock_irqsave(l, f) do { (void)(l); (f) = 0; } while (0)
#define spin_unlock_irqrestore(l, f) do { (void)(l); (void)(f); } while (0)

struct device_node { const char *compat; };
struct acpi_device_id { const char *id; unsigned long driver_data; };
struct device_driver { const struct acpi_device_id *acpi_match_table; const char *name; const void *pm; const void *of_match_table; };
struct device { struct device_node *of_node; struct device *parent; struct device_driver *driver; void *driver_data; };
struct resource { resource_size_t start; resource_size_t end; const char *name; };
#define IORESOURCE_MEM 0x200
static inline resource_size_t resource_size(const struct resource *r) { return r->end - r->start + 1; }

struct platform_device { struct device dev; struct resource res; int irq; };
#define to_platform_device(d) container_of(d, struct platform_device, dev)

static inline void dev_err(const struct device *dev, const char *fmt, ...) { (void)dev; (void)fmt; }
static inline void dev_warn(const struct device *dev, const char *fmt, ...) { (void)dev; (void)fmt; }
static inline void dev_dbg(const struct device *dev, const char *fmt, ...) { (void)dev; (void)fmt; }
extern char g_last_dev_info[256];
static inline void dev_info(const struct device *dev, const char *fmt, ...) {
    va_list ap;
    (void)dev;
    va_start(ap, fmt);
    vsnprintf(g_last_dev_info, sizeof(g_last_dev_info), fmt, ap);
    va_end(ap);
}
extern int g_printk_count;
static inline int printk_deferred(const char *fmt, ...) { (void)fmt; g_printk_count++; return 0; }

extern u32 sim_mmio_read32(const volatile void __iomem *addr);
extern void sim_mmio_write32(u32 val, volatile void __iomem *addr);
extern u8 sim_mmio_read8(const volatile void __iomem *addr);
extern void sim_mmio_write8(u8 val, volatile void __iomem *addr);

#define readl(a) sim_mmio_read32(a)
#define writel(v, a) sim_mmio_write32((u32)(v), (a))
#define ioread32be(a) sim_mmio_read32(a)
#define iowrite32be(v, a) sim_mmio_write32((u32)(v), (a))
#define readb(a) sim_mmio_read8(a)
#define writeb(v, a) sim_mmio_write8((u8)(v), (a))
static inline void iounmap(volatile void __iomem *addr) { (void)addr; }
static inline void __iomem *devm_ioremap(struct device *dev, resource_size_t offset, resource_size_t size) {
    (void)dev; (void)size; return (void __iomem *)(uintptr_t)offset;
}
static inline void *devm_kzalloc(struct device *dev, size_t size, int flags) {
    (void)dev; (void)flags; return calloc(1, size);
}

struct of_device_id { char compatible[64]; };
#define MODULE_DEVICE_TABLE(t, n)
#define MODULE_AUTHOR(s)
#define MODULE_LICENSE(s)
#define MODULE_DESCRIPTION(s)
#define MODULE_ALIAS(s)
#define ACPI_PTR(x) (x)
#define SET_SYSTEM_SLEEP_PM_OPS(s, r)
#define SET_RUNTIME_PM_OPS(s, r, i)
struct dev_pm_ops { int dummy; };
struct platform_driver {
    struct device_driver driver;
    int (*probe)(struct platform_device *);
    int (*remove)(struct platform_device *);
};
#define module_platform_driver(d)

extern struct device_node g_sysc_node;
extern void __iomem *g_sysc_base;
extern bool g_sysc_present;
extern int g_of_node_put_count;

static inline int of_alias_get_id(struct device_node *np, const char *stem) { (void)np; (void)stem; return 0; }
static inline bool of_device_is_compatible(const struct device_node *np, const char *compat) {
    return np && np->compat && strcmp(np->compat, compat) == 0;
}
static inline bool of_device_is_big_endian(const struct device_node *np) { (void)np; return false; }
static inline struct device_node *of_find_compatible_node(struct device_node *from, const char *type, const char *compat) {
    (void)from; (void)type;
    if (g_sysc_present && strcmp(compat, "realtek,rtl819x-sysc") == 0)
        return &g_sysc_node;
    return NULL;
}
static inline void __iomem *of_iomap(struct device_node *np, int index) {
    (void)index;
    return (np == &g_sysc_node) ? g_sysc_base : NULL;
}
static inline void of_node_put(struct device_node *np) {
    if (np == &g_sysc_node) g_of_node_put_count++;
}

static inline bool has_acpi_companion(struct device *dev) { (void)dev; return false; }
static inline const struct acpi_device_id *acpi_match_device(const struct acpi_device_id *ids, const struct device *dev) {
    (void)ids; (void)dev; return NULL;
}
static inline struct resource *platform_get_resource(struct platform_device *dev, unsigned int type, unsigned int num) {
    (void)type; return (num == 0) ? &dev->res : NULL;
}
static inline struct resource *platform_get_resource_byname(struct platform_device *dev, unsigned int type, const char *name) {
    (void)dev; (void)type; (void)name; return NULL;
}
static inline int platform_get_irq(struct platform_device *dev, unsigned int num) {
    return (num == 0) ? dev->irq : -EINVAL;
}
static inline void platform_set_drvdata(struct platform_device *pdev, void *data) { pdev->dev.driver_data = data; }
static inline void *platform_get_drvdata(const struct platform_device *pdev) { return pdev->dev.driver_data; }
static inline void *dev_get_drvdata(const struct device *dev) { return dev->driver_data; }

static inline bool device_property_read_bool(struct device *dev, const char *propname) { (void)dev; (void)propname; return false; }
static inline int device_property_read_u32(struct device *dev, const char *propname, u32 *val) {
    (void)dev;
    if (strcmp(propname, "reg-shift") == 0) { *val = 2; return 0; }
    if (strcmp(propname, "reg-io-width") == 0) { *val = 4; return 0; }
    if (strcmp(propname, "clock-frequency") == 0) { *val = 100000000; return 0; }
    return -EINVAL;
}

struct clk { unsigned long rate; };
static inline struct clk *devm_clk_get(struct device *dev, const char *id) { (void)dev; (void)id; return (struct clk *)ERR_PTR(-ENOENT); }
static inline int clk_prepare_enable(struct clk *clk) { (void)clk; return 0; }
static inline void clk_disable_unprepare(struct clk *clk) { (void)clk; }
static inline unsigned long clk_get_rate(struct clk *clk) { return clk ? clk->rate : 0; }
static inline long clk_round_rate(struct clk *clk, unsigned long rate) { (void)clk; return (long)rate; }
static inline int clk_set_rate(struct clk *clk, unsigned long rate) { (void)clk; (void)rate; return 0; }

struct reset_control { int dummy; };
static inline struct reset_control *devm_reset_control_get_optional_exclusive(struct device *dev, const char *id) { (void)dev; (void)id; return NULL; }
static inline int reset_control_deassert(struct reset_control *rstc) { (void)rstc; return 0; }
static inline int reset_control_assert(struct reset_control *rstc) { (void)rstc; return 0; }

static inline void pm_runtime_get_sync(struct device *dev) { (void)dev; }
static inline void pm_runtime_put_sync_suspend(struct device *dev) { (void)dev; }
static inline void pm_runtime_set_active(struct device *dev) { (void)dev; }
static inline void pm_runtime_enable(struct device *dev) { (void)dev; }
static inline void pm_runtime_disable(struct device *dev) { (void)dev; }
static inline void pm_runtime_put_noidle(struct device *dev) { (void)dev; }

struct dma_device { struct device *dev; };
struct dma_chan { struct dma_device *device; };
struct dma_slave_config { u32 src_maxburst; u32 dst_maxburst; };

struct ktermios { unsigned int c_cflag; unsigned int c_line; };
#define CRTSCTS 020000000000
#define N_IRDA 11
static inline unsigned int tty_termios_baud_rate(struct ktermios *termios) { (void)termios; return 115200; }

#define PORT_8250 1
#define PORT_16550A 4
#define PORT_OCTEON 20
#define UPIO_MEM 2
#define UPIO_MEM32 3
#define UPIO_MEM32BE 6
#define UPF_SKIP_TEST (1U << 6)
#define UPF_SHARE_IRQ (1U << 24)
#define UPF_FIXED_TYPE (1U << 27)
#define UPF_FIXED_PORT (1U << 29)
#define UPSTAT_AUTOCTS (1U << 0)

#define UART_CAP_FIFO (1 << 8)
#define UART_CAP_AFE  (1 << 11)
#define UART_CAP_IRDA (1 << 14)

struct uart_port {
    spinlock_t lock;
    resource_size_t mapbase;
    unsigned char __iomem *membase;
    unsigned int (*serial_in)(struct uart_port *, int);
    void (*serial_out)(struct uart_port *, int, int);
    void (*set_termios)(struct uart_port *, struct ktermios *, struct ktermios *);
    void (*set_ldisc)(struct uart_port *, struct ktermios *);
    int (*handle_irq)(struct uart_port *);
    void (*pm)(struct uart_port *, unsigned int, unsigned int);
    unsigned int irq;
    unsigned int uartclk;
    unsigned int fifosize;
    unsigned char regshift;
    unsigned char iotype;
    unsigned int flags;
    unsigned int status;
    unsigned int type;
    int line;
    struct device *dev;
    void *private_data;
};

struct uart_8250_dma {
    bool (*fn)(struct dma_chan *chan, void *param);
    void *rx_param;
    void *tx_param;
    struct dma_slave_config rxconf;
    struct dma_slave_config txconf;
};

struct uart_8250_port {
    struct uart_port port;
    struct uart_8250_dma *dma;
    unsigned short capabilities;
    int (*dl_read)(struct uart_8250_port *);
    void (*dl_write)(struct uart_8250_port *, int);
};

#define up_to_u8250p(p) container_of(p, struct uart_8250_port, port)

extern int g_force_idle_count;
static inline void serial8250_clear_and_reinit_fifos(struct uart_8250_port *p) { (void)p; g_force_idle_count++; }
extern int g_serial8250_irq_handled;
static inline int serial8250_handle_irq(struct uart_port *p, unsigned int iir) { (void)p; (void)iir; return g_serial8250_irq_handled; }
static inline void serial8250_do_pm(struct uart_port *p, unsigned int s, unsigned int o) { (void)p; (void)s; (void)o; }
static inline void serial8250_do_set_termios(struct uart_port *p, struct ktermios *t, struct ktermios *o) { (void)p; (void)t; (void)o; }
static inline void serial8250_do_set_ldisc(struct uart_port *p, struct ktermios *t) { (void)p; (void)t; }
extern struct uart_8250_port g_registered_port;
static inline int serial8250_register_8250_port(struct uart_8250_port *up) { g_registered_port = *up; return 0; }
static inline void serial8250_unregister_port(int line) { (void)line; }
static inline void serial8250_suspend_port(int line) { (void)line; }
static inline void serial8250_resume_port(int line) { (void)line; }
#endif
"""

DW8250_SIM_MAIN_C = r"""#include "drivers/tty/serial/8250/8250_dw.c"
#include <assert.h>

#define UART_BASE_ADDR 0x18147000UL
#define SYSC_BASE_ADDR 0x18000000UL

char g_last_dev_info[256];
int g_printk_count;
int g_force_idle_count;
int g_serial8250_irq_handled;
struct uart_8250_port g_registered_port;
struct device_node g_sysc_node = { .compat = "realtek,rtl819x-sysc" };
void __iomem *g_sysc_base = (void __iomem *)SYSC_BASE_ADDR;
bool g_sysc_present = true;
int g_of_node_put_count;

static u32 g_soc_id;
static u32 g_uart_regs[64];
static int g_write_offsets[16];
static int g_write_count;

u32 sim_mmio_read32(const volatile void __iomem *addr)
{
    uintptr_t a = (uintptr_t)addr;
    if (a == SYSC_BASE_ADDR)
        return g_soc_id;
    assert(a >= UART_BASE_ADDR && a < UART_BASE_ADDR + sizeof(g_uart_regs));
    return g_uart_regs[(a - UART_BASE_ADDR) >> 2];
}

void sim_mmio_write32(u32 val, volatile void __iomem *addr)
{
    uintptr_t a = (uintptr_t)addr;
    assert(a >= UART_BASE_ADDR && a < UART_BASE_ADDR + sizeof(g_uart_regs));
    g_uart_regs[(a - UART_BASE_ADDR) >> 2] = val;
    if (g_write_count < 16)
        g_write_offsets[g_write_count++] = (int)(a - UART_BASE_ADDR);
}

u8 sim_mmio_read8(const volatile void __iomem *addr)
{
    return (u8)sim_mmio_read32(addr);
}

void sim_mmio_write8(u8 val, volatile void __iomem *addr)
{
    sim_mmio_write32(val, addr);
}

static void run_case(u32 soc_id, bool sysc_present, bool expect_non_vg)
{
    memset(g_uart_regs, 0, sizeof(g_uart_regs));
    memset(&g_registered_port, 0, sizeof(g_registered_port));
    memset(g_last_dev_info, 0, sizeof(g_last_dev_info));
    g_soc_id = soc_id;
    g_sysc_present = sysc_present;
    g_uart_regs[UART_LCR] = 0x03;
    g_force_idle_count = 0;
    g_printk_count = 0;
    g_of_node_put_count = 0;
    g_serial8250_irq_handled = 0;

    struct device_node uart_np = { .compat = "realtek,rtl8197f-uart" };
    struct platform_device pdev = {
        .dev = { .of_node = &uart_np },
        .res = { .start = UART_BASE_ADDR, .end = UART_BASE_ADDR + 0xff },
        .irq = 9,
    };

    int rc = dw8250_platform_driver.probe(&pdev);
    assert(rc == 0);
    assert(g_of_node_put_count == (sysc_present ? 1 : 0));

    struct uart_8250_port *up = &g_registered_port;
    struct uart_port *p = &up->port;
    struct dw8250_data *d = p->private_data;

    assert(d->is_rtl8197f == 1);
    assert(p->type == PORT_16550A);
    assert((p->flags & (UPF_SHARE_IRQ | UPF_FIXED_PORT | UPF_SKIP_TEST | UPF_FIXED_TYPE)) ==
           (UPF_SHARE_IRQ | UPF_FIXED_PORT | UPF_SKIP_TEST | UPF_FIXED_TYPE));
    assert(p->fifosize == 0);
    assert(up->dma == NULL);

    if (expect_non_vg) {
        assert(d->tx_reg == 9 && d->rx_reg == 9 && d->adjlcr == 1);
        assert(up->dl_read == rtl8197f_dl_read);
        assert(up->dl_write == rtl8197f_dl_write);
        assert(strstr(g_last_dev_info, "mode=non-vg tx_reg=9 rx_reg=9 adjlcr=1") != NULL);

        g_uart_regs[9] = 0xaa;
        up->dl_write(up, 0x0136);
        assert(g_uart_regs[UART_DLL] == 0x36);
        assert(g_uart_regs[UART_DLM] == 0x01);
        assert(g_uart_regs[9] == 0xaa);
        assert(up->dl_read(up) == 0x0136);

        g_write_count = 0;
        p->serial_out(p, UART_LCR, 0x13);
        assert(g_force_idle_count == 0);
        assert(g_uart_regs[UART_LCR] == 0x11 && d->last_lcr == 0x11);
        assert(g_write_count == 1 && g_write_offsets[0] == 0x0c);

        dw8250_serial_out(p, UART_LCR, 0x83);
        assert(g_force_idle_count == 0);
        assert(g_uart_regs[UART_LCR] == 0x81 && d->last_lcr == 0x81);

        dw8250_serial_out32be(p, UART_LCR, 0x0b);
        assert(g_force_idle_count == 0);
        assert(g_uart_regs[UART_LCR] == 0x09 && d->last_lcr == 0x09);

        g_write_count = 0;
        p->serial_out(p, UART_TX, 'Z');
        assert(g_write_count == 1 && g_write_offsets[0] == 0x24 && g_uart_regs[9] == 'Z');
    } else {
        assert(d->tx_reg == UART_TX && d->rx_reg == UART_RX && d->adjlcr == 0);
        assert(up->dl_read == NULL);
        assert(up->dl_write == NULL);
        assert(strstr(g_last_dev_info, "mode=vg-std tx_reg=0 rx_reg=0 adjlcr=0") != NULL);

        g_write_count = 0;
        p->serial_out(p, UART_LCR, 0x13);
        assert(g_force_idle_count == 0);
        assert(g_uart_regs[UART_LCR] == 0x13 && d->last_lcr == 0x13);
        assert(g_write_count == 1 && g_write_offsets[0] == 0x0c);

        dw8250_serial_out(p, UART_LCR, 0x83);
        assert(g_force_idle_count == 0);
        assert(g_uart_regs[UART_LCR] == 0x83 && d->last_lcr == 0x83);

        dw8250_serial_out32be(p, UART_LCR, 0x0b);
        assert(g_force_idle_count == 0);
        assert(g_uart_regs[UART_LCR] == 0x0b && d->last_lcr == 0x0b);

        g_write_count = 0;
        p->serial_out(p, UART_TX, 'A');
        assert(g_write_count == 1 && g_write_offsets[0] == 0x00 && g_uart_regs[0] == 'A');
    }

    u8 expected_lcr = d->last_lcr;
    g_uart_regs[UART_LCR] = 0x00;
    g_uart_regs[UART_IIR] = UART_IIR_BUSY;
    assert(p->handle_irq(p) == 1);
    assert(g_uart_regs[UART_LCR] == expected_lcr);
    assert(d->diag_total == 0 && d->diag_dumped == 0);

    /* Normal handled traffic (>512 IRQs) must NEVER trigger diag or steal UART_RX. */
    g_serial8250_irq_handled = 1;
    g_uart_regs[UART_IIR] = UART_IIR_RDI;
    for (int i = 0; i < 600; i++)
        assert(p->handle_irq(p) == 1);
    assert(d->diag_total == 0 && d->diag_dumped == 0 && g_printk_count == 0);

    /* 512 consecutive unhandled IRQs still trigger the bounded one-shot diagnostic. */
    g_serial8250_irq_handled = 0;
    g_uart_regs[UART_IIR] = UART_IIR_RX_TIMEOUT;
    g_uart_regs[UART_LSR] = UART_LSR_DR;
    for (int i = 0; i < 512; i++)
        assert(p->handle_irq(p) == 0);
    assert(d->diag_dumped == 1);
    assert(g_printk_count == 2);

    free(d);
}

int main(void)
{
    run_case(0x81970000U, true, false);
    run_case(0x81970001U, true, false);
    run_case(0x8197F000U, true, true);
    run_case(0x00000000U, false, false);
    return 0;
}
"""

def newc(name,body=b'',mode=0o100644,ino=1):
    name=name.encode()+b'\0';f=(ino,mode,0,0,1,0,len(body),0,0,0,0,len(name),0);header=b'070701'+b''.join(f'{x:08x}'.encode() for x in f)+name;header+=b'\0'*((-len(header))%4);return header+body+b'\0'*((-len(body))%4)
class ParserTests(unittest.TestCase):
 def test_cpio_regular_and_trailer(self):
  data=newc('init',b'hello')+newc('TRAILER!!!',ino=2);e,end=da.parse_cpio(data);self.assertEqual(e[0]['data'],b'hello');self.assertEqual(end,len(data))
 def test_cpio_symlink_only_parsed(self):
  data=newc('link',b'../init',0o120777)+newc('TRAILER!!!',ino=2);e,_=da.parse_cpio(data);self.assertEqual(e[0]['data'],b'../init')
 def test_cpio_path_traversal_rejected(self):
  for n in ('../x','/etc/passwd','x/../../y'):
   with self.subTest(n=n),self.assertRaises(ValueError):da.parse_cpio(newc(n))
 def test_cpio_truncation_rejected(self):
  with self.assertRaises(ValueError):da.parse_cpio(newc('init',b'abc')[:-1])
 def test_cpio_identical_duplicate_allowed_and_marked(self):
  data=newc('init')+newc('init',ino=2)+newc('TRAILER!!!',ino=3);e,_=da.parse_cpio(data);self.assertEqual(len(e),3);self.assertEqual(e[1]['duplicate_of_archive_offset'],0)
 def test_cpio_conflicting_duplicate_rejected(self):
  with self.assertRaises(ValueError):da.parse_cpio(newc('init',b'a')+newc('init',b'b',ino=2))
 def test_find_cpio_keeps_earliest_root_archive_with_safe_duplicates(self):
  parts=[newc('dev',mode=0o040755,ino=1)]+[newc(f'file{i:03d}',ino=i+10) for i in range(100)]+[newc('init',ino=200),newc('etc/inittab',ino=201),newc('dev',mode=0o040755,ino=202),newc('TRAILER!!!',ino=203)];entries,start,end=da.find_cpio(b''.join(parts));self.assertEqual(start,0);self.assertEqual(len(entries),105);self.assertEqual(entries[-2]['path'],'dev');self.assertIn('duplicate_of_archive_offset',entries[-2])
 def test_cpio_count_bounds(self):
  d=bytearray(newc('init'));d[94:102]=b'ffffffff'
  with self.assertRaises(ValueError):da.parse_cpio(bytes(d))
 def test_fdt_truncation_rejected(self):
  with self.assertRaises(ValueError):da.parse_fdt(b'\xd0\x0d\xfe\xed')
 def test_fdt_bounds_rejected(self):
  with self.assertRaises(ValueError):da.parse_fdt(struct.pack('>10I',0xd00dfeed,40,400,800,16,17,16,0,4,8))
 def test_no_lzma_rejected(self):
  with self.assertRaises(ValueError):da.unpack_lzma(bytes(65536))
 def test_lzma_actual_roundtrip(self):
  payload=b'Linux version fixture\0'+bytes(range(256))*300
  from lzma_test_fixture import load_fixture
  encoded=load_fixture();image=bytes(65536)+bytes(encoded)
  with self.assertRaises(ValueError):da.unpack_lzma(image)
  image=bytes(1024)+bytes(encoded)+bytes(65536);decoded,info=da.unpack_lzma(image);self.assertEqual(decoded,payload);self.assertEqual(info['stream_offset'],1024)
 def test_no_spi_table_is_unknown_not_pass(self):
  with self.assertRaises(ValueError):da.flash_table(b'BH25Q64\x68\x40\x17'+bytes(65536))
 def test_flash_struct_size(self):self.assertEqual(struct.calcsize('<I6sBxI4H'),24)
class SourceTests(unittest.TestCase):
 def test_dev_profile_added_once(self):
  src='DEVICE_VARS += IMAGE_SIZE\ndefine Device/RSD0614\nendef\n';once=hs.patch_image_makefile(src);self.assertEqual(hs.patch_image_makefile(once),once);self.assertIn('IMAGE_SIZE DEV_PROFILE',once)
 def test_missing_device_rejected(self):
  with self.assertRaises(ValueError):hs.patch_image_makefile('DEVICE_VARS += IMAGE_SIZE\n')
 def test_missing_export_anchor_rejected(self):
  with self.assertRaises(ValueError):hs.patch_image_makefile('define Device/RSD0614\nendef\n')
 def test_irq_diagnostic_mask_patch_idempotent(self):
  src='prefix\n'+hs.IRQ_UNSAFE_BLOCK+'\nsuffix\n';one=hs.patch_irq_source(src);self.assertEqual(hs.patch_irq_source(one),one);self.assertIn('ic_w32(BIT(15)|BIT(21)|BIT(29), REALTEK_IC_REG_STATUS);',one);self.assertIn('ic_w32(BIT(21), REALTEK_IC_REG_MASK);',one);self.assertIn('ic_w32(BIT(15), REALTEK_IC_REG2_MASK);',one);self.assertIn('return BIT(15)|BIT(21)|BIT(29);',one);self.assertNotIn('// Return only MARK1',one)
 def test_done_script_never_mounts_persistent_root(self):
  done=hs.BASE_FILES['etc/init.d/done'];self.assertNotIn('mount_root',done);self.assertNotIn('/dev/mtd',done);self.assertNotIn('sysupgrade',done);self.assertIn('set_state done',done)
 def test_boot_script_removes_persistent_root_fallback(self):
  src='#!/bin/sh /etc/rc.common\nboot() {\n'+hs.BOOT_MOUNT_ROOT_LINE+'\t/sbin/kmodloader\n}\n';one=hs.patch_boot_script(src);self.assertEqual(hs.patch_boot_script(one),one);self.assertNotIn('mount_root',one);self.assertIn('kmodloader',one)
 def test_default_network_does_not_synthesize_eth_interfaces(self):
  src=". /lib/functions/uci-defaults.sh\nboard_config_update\n"+hs.DEFAULT_NETWORK_UNSAFE+"board_config_flush\n";one=hs.patch_default_network_script(src);self.assertEqual(hs.patch_default_network_script(one),one);self.assertNotIn("ucidef_set_interface_lan 'eth0'",one);self.assertNotIn('eth1',one);self.assertIn('board_config_flush',one)
 def test_kernel_config_idempotent(self):
  src='CONFIG_NET_RTL819X=y\nCONFIG_RTL8192CD=m\nCONFIG_RTL8197F_WMAC=y\nCONFIG_SPI_SHEIPA=y\n';one=hs.patch_kernel_config(src);self.assertEqual(hs.patch_kernel_config(one),one);self.assertIn('CONFIG_SPI_SHEIPA=y',one);self.assertIn('CONFIG_NET_RTL819X=y',one)
  for key in hs.DISABLE_KERNEL:self.assertIn('# '+key+' is not set',one)
 def test_m2_wired_base_files_safety_and_network_invariants(self):
  self.assertNotIn('etc/config/network',hs.BASE_FILES)
  for name,body in hs.BASE_FILES.items():
   for forbidden in ('dir842','/proc/rtl865x_gw','192.168.0.','172.16.','AUTOBURN 1','FLW ','mtd write','sysupgrade'):self.assertNotIn(forbidden,body,name)
   macs=set(re.findall(r'\b[0-9a-fA-F]{2}(?:[:-][0-9a-fA-F]{2}){5}\b',body))
   allowed_macs={'02:06:14:00:00:01','02:06:14:00:00:02'}
   if name=='lib/netifd/wireless/rtl8192cd.sh':
    allowed_macs.add('00:00:00:00:00:00')
   self.assertTrue(macs<=allowed_macs,(name,macs))
   if name!='usr/sbin/rsd0614-survey':
    self.assertNotIn('/dev/mtd',body,name)
  self.assertEqual(hs.BASE_FILES['etc/sysctl.d/31-rsd0614-lowmem.conf'],'vm.min_free_kbytes=2048\n')
  bnet=hs.BASE_FILES['etc/board.d/02_network']
  self.assertIn('ucidef_set_interfaces_lan_wan "eth0.2" "eth0.1"',bnet)
  self.assertIn('ucidef_add_switch "switch0" "4:wan" "0:lan" "1:lan" "2:lan" "3:lan" "6t@eth0"',bnet)
  self.assertIn('02:06:14:00:00:01',bnet);self.assertIn('02:06:14:00:00:02',bnet)
  unet=hs.BASE_FILES['etc/uci-defaults/99-rsd0614-network']
  for tok in ("name='switch0'","ports='4 6t'","ports='0 1 2 3 6t'","ipaddr='192.168.1.1'","multicast_to_unicast='0'","delete network.wan_eth0_1_dev","flow_offloading='1'","flow_offloading_hw='0'","commit firewall","notinterface='wlan0-vxd'","notinterface='wlan1-vxd'","commit dhcp","proto='dhcp'","hostname='RSD0614-OpenWrt'","RSD0614-OpenWrt-5G","RSD0614-OpenWrt-2G","phy='wlan0'","phy='wlan1'","country='US'"):self.assertIn(tok,unet)
  for bad_u in ("band='76'","band='11'"):self.assertNotIn(bad_u,unet)
  hp=hs.BASE_FILES['etc/hotplug.d/iface/35-rsd0614-subnet-check']
  self.assertTrue(hp.startswith('#!/bin/sh\n'))
  for tok in ('rsd0614_check_subnet','SUBNET CONFLICT:','auto_renumber_on_conflict','192.168.8.1','192.168.9.1'):self.assertIn(tok,hp)
  self.assertNotIn('exit ',hp)
  ninit=hs.BASE_FILES['etc/init.d/rsd0614-net']
  self.assertTrue(ninit.startswith('#!/bin/sh /etc/rc.common\n'))
  self.assertNotIn('USE_PROCD',ninit)
  for tok in ('START=97','/sys/module/rtl819x/parameters/hwnat','/sys/module/rtl819x/parameters/fabric_gw_rearm','swconfig dev switch0 set apply 1','/tmp/Wireless'):self.assertIn(tok,ninit)
  rbtn=hs.BASE_FILES['etc/rc.button/reset']
  self.assertTrue(rbtn.startswith('#!/bin/sh\n'))
  self.assertIn('-ge 3',rbtn);self.assertIn('reboot',rbtn)
  for bad_r in ('jffs2reset','mount_root','firstboot','mtd '):self.assertNotIn(bad_r,rbtn)
  wsh=hs.BASE_FILES['lib/netifd/wireless/rtl8192cd.sh']
  self.assertTrue(wsh.startswith('#!/bin/sh\n'))
  for tok in ('init_wireless_driver "$@"','_rtl_brsnoop_hairpin=1','block_relay_val=2','00:00:00:00:00:00|[0-9a-fA-F][13579bdfBDF]:*','psk+psk2)','psk+psk2+*)','rtl8192cd_check_unsupported_mode','for_each_interface "ap" rtl8192cd_emit_vif','for_each_interface "sta" rtl8192cd_emit_vif','NO_ROOT_VIF','add_driver rtl8192cd','lock "$LOCKFILE"','lock -u "$LOCKFILE"','/tmp/Wireless','/sys/class/net/','VHT80','HT40+|VHT40+) echo 2','HT40-|VHT40-) echo 1','HT40|VHT40)','rtl_derive_band','rtl_emit_country','00|VN|SG|KR|','${phy_ifname}_ampdu=1','${phy_ifname}_shortGI20M=1','${phy_ifname}_shortGI40M=1','${phy_ifname}_shortGI80M=1','rtl_validate_psk','rtl_is_safe_value','rtl_is_valid_phy','rtl_is_valid_mac','rtl_is_uint_range','rtl_normalize_bssid','rtl_sta_needs_nat25','rtl_down_radio','${ifname}_opmode=8','${ifname}_ssid=ANY','${ifname}_bssid2join=','${ifname}_nat25_disable=','${phy_ifname}_vap_enable=','${phy_ifname}-vxd','${phy_ifname}-va0','${p}_802_1x=0','${p}_802_1x=1','sae-mixed','EMPTY_SSID','BAD_SSID','BAD_BSSID','BAD_PHY','BAD_IFNAME','BAD_CHANNEL','BAD_RADIO_PARAM','BAD_MAXASSOC','TOO_MANY_STA','TOO_MANY_VIFS','coexist_val=0','coexist_val=1','_coexist=$coexist_val','chmod 700','umask 077','wireless_set_retry 0','BAD_MACADDR'):self.assertIn(tok,wsh)
  for bad in ('led_type','encmode=6','mib_all','phyBandSelect','NO_VALID_VIF','config_add_boolean hidden isolate'):self.assertNotIn(bad,wsh)
  self.assertIn('[mib_rf_key_fields]',hs.BASE_FILES['usr/sbin/rsd0614-survey'])
  self.assertIn('SKIP_PROBE: wmac',hs.BASE_FILES['usr/sbin/rsd0614-survey'])
  self.assertIn('SKIP_PROBE: pcie0',hs.BASE_FILES['usr/sbin/rsd0614-survey'])
 def test_m3_wifi_patch_and_package_safety_invariants(self):
  p=(ROOT/'patches/rtl8192cd-4.14-rsd0614.patch').read_text()
  for req in ('get_mtd_device_nm("cfg")','mtd_read(','put_mtd_device(','rockspace,rsd0614','0xB8003000','0xB8003004','BIT(29)','CONFIG_MW5_LEGACY_WEXT','kernel_read(','CONFIG_RTL_TAROKO_OFFLOAD','LINUX_VERSION_CODE < KERNEL_VERSION(4,5,0)','LINUX_VERSION_CODE < KERNEL_VERSION(5, 0, 0)','CONFIG_RTL_SHRINK_MEMORY_SIZE','#define NUM_TX_DESC         256','#define MAX_RX_BUF_LEN      2600','GET_CHIP_VER(priv) == VERSION_8814B','coherent_tx ? coherent_bd','HCI_TX_DMA_QUEUE_HI0_V2','InterruptMaskExt','mac_pton(ascii_mac, addr)','keeping fallback','int rtl_giwname(','(iw_handler) rtl_giwname,','int rtl_giwtxpow(','(iw_handler) rtl_giwtxpow,','struct iw_statistics *rtl8192cd_get_wireless_stats(','.get_wireless_stats = rtl8192cd_get_wireless_stats,','range->freq[i].i = priv->available_chnl[i];','VHT_MCS_DATA_RATE','pstat_sta->cmn_info.ra_info.curr_tx_bw <= 2','use_sta_rate = 1;','pstat->cmn_info.ra_info.curr_tx_bw <= 2','(GET_CHIP_VER(priv) == VERSION_8814B)) && (errorFlag == 0xffff0000)','pstat->cmn_info.ra_info.ramask','priv->pshare->offset_2nd_chan == HT_2NDCH_OFFSET_BELOW','priv->pmib->dot11nConfigEntry.dot11nUse40M = CHANNEL_WIDTH_20;','IW_ENCODE_NOKEY','erq->length = 16;','memset(key, 0, 16);','netif_carrier_on(dev);','netif_carrier_off(dev);','SET_NETDEV_DEV(dev, priv->pshare->linux_dev);','kfree(mibstr);','#define TX_HIQ_NUM_8814B                20','REG_HI16Q_TXBD_DESA_L','rsd0614_amsdu_txbd_dma','IE0_SET_TX_DESC_DATARATE(IE0_head, 4)','alloc_desc_bcn_addr','REG_P0HI16Q_HI17Q_TXBD_NUM','HCI_TX_DMA_QUEUE_CMD_V2','MappingTxQueue88XX;','CAMProgramEntry88XX_V1;','wait_cnt = 0;','u2Byte HIQ_En = 0;','PrepareTXBDHandler(priv) == RT_STATUS_FAILURE','desc_dma_buf_virt_amsdu','dot11RsnIE.rsnielen = 0;','if (IS_ROOT_INTERFACE(priv) && GET_VXD_PRIV(priv))','dot118021xAlgrthm = 0;','tmp1byte = HAL_RTL_R8(REG_AUTO_LLT_V1) | BIT0;','rtl8192cd_init_one(NULL, NULL, wdev, -1)','rtl8192cd_init_one(NULL, NULL, wdev, vidx)','br_port_exists(netdev)','br_port->br->dev->dev_addr','skb_tailroom(skb) < 6','skb_cloned(skb) && pskb_expand_head(skb, 0, 0, GFP_ATOMIC)','use_vxd_diff_mac = 1;','skb_queue_purge(&priv->pshare->linux6_rx_delivery);','WLAN_HDR_A3_LEN + _TIMESTAMP_','PROBE_FRAME_SIZE','is_MAC_v4','BIT__ADDRCAM_ADDR((camIdx*8)+i)','if (!priv->site_survey)','priv->vap_init_seq >= 0','count ? (sum / (int)count) : 0','HAL_IS_VXD_INTERFACE(Adapter)','HAL_RTL_R8(REG_SUB_BCN_SPACE)','wlan_sta_state_notify','end_option(dhcph->options, opts_len)','scnprintf(','GET_ROOT(priv)->auto_channel == 1','i < ADDR_CAM_ENTRY_NUM','get_dhcp_option_bounded','optionptr[i + OPT_LEN]','ulen >= sizeof(udphdr)','#include <linux/vmalloc.h>','iter++ < NUM_STAT','(ie_len >= 6)','(ie_len >= 2)','vmalloc(MAX_CONFIG_FILE_SIZE)','vfree(mem_ptr);','RTL_W8(TXPAUSE, RTL_R8(TXPAUSE) & ~STOP_BCN);','retry_phw->rx_infoL','proc_mkdir_mode(dev->name, 0500, NULL)','"<redacted>"','#if 0 && defined(RTLWIFINIC_GPIO_CONTROL)','(my_11w != NO_MGMT_FRAME_PROTECTION) && (priv->pmib->dot11Bss.bss_akm_suite & BIT(AKM_PSK_SHA256))','dec_limit','&& PEER_PMF_CAP && pstat->isPMF','unsigned int bss_akm_suite = 0;','ClearADDRCAMHandler(priv, pstat)','HAL_RTL_R8(REG_FWHW_TXQ_CTRL + 2) & ~BIT6','if (!priv->pmib->ethBrExtInfo.nat25_disable || GET_BR_PORT(priv->dev))','delay_refill_rxdesc(priv);','toSetKey = 0;','char kbuf[64];','arp->ar_hln != ETH_ALEN','Adapter->interface_addrcam_entry = -1;','ClearADDRCAMHandler(priv, sta);'):self.assertIn(req,p)
  for bad in ('mtd_write','mtd_erase','mtd_unlock','AUTOBURN 1','ERASECHIP'):self.assertNotIn(bad,p)
  mk=(ROOT/'packages/rtl8192cd-rsd0614/Makefile').read_text()
  for req in ('KernelPackage/rtl8192cd-rsd0614','CONFIG_MW5_LEGACY_WEXT=y','CONFIG_RTL8192CD_LINUX6_BUS=y','CONFIG_WLAN_HAL_8197G=y','CONFIG_WLAN_HAL_8814BE=y','CONFIG_RTL_SHRINK_MEMORY_SIZE=y','CONFIG_PHY_EAT_40MHZ=y','CONFIG_RTL_CLIENT_MODE_SUPPORT=y','CONFIG_RTL_REPEATER_MODE_SUPPORT=y','CONFIG_VXD_DIFF_MAC=y','AutoLoad,60,rtl8192cd'):self.assertIn(req,mk)
  self.assertNotIn('CONFIG_MW5_OEM_WLAN_ORDER=y',mk)
  iwp=(ROOT/'patches/iwinfo-wext-rsd0614.patch').read_text()
  for req in ('wext_resolve_ifname','wext_valid_ifname','wext_parse_rtl_sta_info_file','wext_parse_rtl_mib_auth_file','wext_parse_rtl_link_time','c->auth_suites = IWINFO_KMGMT_PSK;','wext_strip_vif_suffix','iwinfo_uci_free();','IWINFO_AUTH_OPEN | IWINFO_AUTH_SHARED','/proc/%s/sta_info','/proc/%s/mib_auth','IW_QUAL_NOISE_INVALID','.htmode           = wext_get_htmode','.survey           = wext_get_survey','.lookup_phy       = wext_lookup_phy','if (len < 2)','ielen >= iebuf[1] + 2','buflen >= 0xFFFF','"SAE"','"OWE"','"expired_time:"'):self.assertIn(req,iwp)
  rpcdp=(ROOT/'patches/rpcd-iwinfo-wext-rsd0614.patch').read_text()
  for req in ('"wext"','rpc_iwinfo_close();','!iw->survey(ifname, res, &len)'):self.assertIn(req,rpcdp)
 def test_v563_rtl8192cd_netifd_helpers(self):
  wsh=hs.BASE_FILES['lib/netifd/wireless/rtl8192cd.sh']
  # Extract pure helper definitions between rtl_htmode_to_use40m and rtl_merge_fragments
  helpers=wsh[wsh.index('rtl_htmode_to_use40m()'):wsh.index('rtl_merge_fragments()')]
  probe=(
   'set -eu\n'+helpers+'\n'
   'test "$(rtl_htmode_to_offset HT40 1 6)" = "2"\n'
   'test "$(rtl_htmode_to_offset HT40 1 11)" = "1"\n'
   'test "$(rtl_htmode_to_offset HT40 2 36)" = "0"\n'
   'test "$(rtl_htmode_to_offset HT40+ 1 11)" = "2"\n'
   'test "$(rtl_htmode_to_offset HT40- 1 1)" = "1"\n'
   'test "$(rtl_htmode_to_offset VHT80 2 36)" = "0"\n'
   'test "$(rtl_derive_band 2 VHT80)" = "76"\n'
   'test "$(rtl_derive_band 2 HT40)" = "12"\n'
   'test "$(rtl_derive_band 2 NONE)" = "4"\n'
   'test "$(rtl_derive_band 1 HT20)" = "11"\n'
   'test "$(rtl_derive_band 1 NONE)" = "3"\n'
   'test "$(rtl_country_to_regdomain US)" = "1"\n'
   'test "$(rtl_country_to_regdomain CA)" = "2"\n'
   'test "$(rtl_country_to_regdomain VN)" = "15"\n'
   'test "$(rtl_country_to_regdomain SG)" = "15"\n'
   'test "$(rtl_country_to_regdomain KR)" = "15"\n'
   'test "$(rtl_country_to_regdomain AU)" = "15"\n'
   'test "$(rtl_country_to_regdomain 00)" = "15"\n'
   'test "$(rtl_country_to_regdomain CN)" = "13"\n'
   'test "$(rtl_country_to_regdomain TW)" = "11"\n'
   'test "$(rtl_country_to_regdomain JP)" = "6"\n'
   'test "$(rtl_country_to_regdomain RU)" = "12"\n'
   'test "$(rtl_country_to_regdomain IL)" = "7"\n'
   'test "$(rtl_country_to_regdomain DE)" = "3"\n'
   'test "$(rtl_country_to_regdomain EU)" = "3"\n'
   'test "$(rtl_country_to_regdomain 3)" = "3"\n'
   'c_vn="$(rtl_emit_country wlan0 VN 15)"\n'
   'printf "%s\\n" "$c_vn" | grep -qx "wlan0_regdomain=15"\n'
   'printf "%s\\n" "$c_vn" | grep -qx "wlan0_countrystr=VN"\n'
   'printf "%s\\n" "$c_vn" | grep -qx "wlan0_country2reg=0"\n'
   'c_de="$(rtl_emit_country wlan0 DE 3)"\n'
   'printf "%s\\n" "$c_de" | grep -qx "wlan0_regdomain=3"\n'
   'printf "%s\\n" "$c_de" | grep -qx "wlan0_countrystr=DE"\n'
   'printf "%s\\n" "$c_de" | grep -qx "wlan0_country2reg=1"\n'
   'c_eu="$(rtl_emit_country wlan1 EU 3)"\n'
   'printf "%s\\n" "$c_eu" | grep -qx "wlan1_regdomain=3"\n'
   'printf "%s\\n" "$c_eu" | grep -qx "wlan1_countrystr=00"\n'
   'printf "%s\\n" "$c_eu" | grep -qx "wlan1_country2reg=0"\n'
   'c_def="$(rtl_emit_country wlan0 "" 1)"\n'
   'printf "%s\\n" "$c_def" | grep -qx "wlan0_countrystr=US"\n'
   'printf "%s\\n" "$c_def" | grep -qx "wlan0_country2reg=1"\n'
   'rtl_is_safe_value "RSD0614-OpenWrt"\n'
   'rtl_is_safe_value "my\\\\rpass"\n'
   '! rtl_is_safe_value \'bad"quote\' || exit 1\n'
   '! rtl_is_safe_value "$(printf "line1\\nline2")" || exit 1\n'
   '! rtl_is_safe_value "$(printf "bad\\rcr")" || exit 1\n'
   'rtl_is_valid_phy wlan0\n'
   'rtl_is_valid_phy wlan12\n'
   '! rtl_is_valid_phy "../tmp" || exit 1\n'
   '! rtl_is_valid_phy "eth0" || exit 1\n'
   'rtl_is_valid_mac "02:06:14:00:00:01"\n'
   'rtl_is_valid_mac "00:11:22:33:44:55"\n'
   '! rtl_is_valid_mac "00:00:00:00:00:00" || exit 1\n'
   '! rtl_is_valid_mac "ff:ff:ff:ff:ff:ff" || exit 1\n'
   '! rtl_is_valid_mac "01:00:5e:00:00:01" || exit 1\n'
   '! rtl_is_valid_mac "33:33:00:00:00:01" || exit 1\n'
   '! rtl_is_valid_mac "02:06:14:00:00:GG" || exit 1\n'
   'rtl_is_uint_range 36 0 196\n'
   '! rtl_is_uint_range 197 0 196 || exit 1\n'
   '! rtl_is_uint_range "36abc" 0 196 || exit 1\n'
   'test "$(rtl_normalize_bssid "AA:BB:CC:dd:ee:FF")" = "aabbccddeeff"\n'
   '! rtl_normalize_bssid "not-a-mac" >/dev/null || exit 1\n'
   'test "$(rtl_sta_needs_nat25 0 wwan)" = "0"\n'
   'test "$(rtl_sta_needs_nat25 1 lan)" = "1"\n'
   'test "$(rtl_sta_needs_nat25 "" wwan)" = "1"\n'
   'rtl_validate_psk "rsd0614test"\n'
   'rtl_validate_psk "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"\n'
   '! rtl_validate_psk "short77" || exit 1\n'
   '! rtl_validate_psk \'bad"pass1234\' || exit 1\n'
   '! rtl_validate_psk "zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz" || exit 1\n'
   '! rtl_validate_psk "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0" || exit 1\n'
   'out_open="$(rtl_emit_encryption wlan0 none "")"\n'
   'printf "%s\\n" "$out_open" | grep -qx "wlan0_encmode=0"\n'
   'printf "%s\\n" "$out_open" | grep -qx "wlan0_802_1x=0"\n'
   'out="$(rtl_emit_encryption wlan0 psk2+tkip rsd0614test)"\n'
   'printf "%s\\n" "$out" | grep -qx "wlan0_encmode=2"\n'
   'printf "%s\\n" "$out" | grep -qx "wlan0_802_1x=1"\n'
   'out2="$(rtl_emit_encryption wlan0 psk2 rsd0614test)"\n'
   'printf "%s\\n" "$out2" | grep -qx "wlan0_encmode=4"\n'
   'printf "%s\\n" "$out2" | grep -qx "wlan0_802_1x=1"\n'
   'out_sae="$(rtl_emit_encryption wlan0 sae-mixed rsd0614test)"\n'
   'printf "%s\\n" "$out_sae" | grep -qx "wlan0_psk_enable=2"\n'
   'printf "%s\\n" "$out_sae" | grep -qx "wlan0_encmode=4"\n'
   'printf "%s\\n" "$out_sae" | grep -qx "wlan0_802_1x=1"\n'
   'out_mix="$(rtl_emit_encryption wlan0 psk+psk2 rsd0614test)"\n'
   'printf "%s\\n" "$out_mix" | grep -qx "wlan0_psk_enable=3"\n'
   'printf "%s\\n" "$out_mix" | grep -qx "wlan0_wpa_cipher=10"\n'
   'printf "%s\\n" "$out_mix" | grep -qx "wlan0_wpa2_cipher=10"\n'
   'out_mixc="$(rtl_emit_encryption wlan0 psk+psk2+ccmp rsd0614test)"\n'
   'printf "%s\\n" "$out_mixc" | grep -qx "wlan0_psk_enable=3"\n'
   'printf "%s\\n" "$out_mixc" | grep -qx "wlan0_wpa_cipher=8"\n'
   'printf "%s\\n" "$out_mixc" | grep -qx "wlan0_wpa2_cipher=8"\n'
   'out_psk="$(rtl_emit_encryption wlan0 psk rsd0614test)"\n'
   'printf "%s\\n" "$out_psk" | grep -qx "wlan0_wpa_cipher=10"\n'
   'printf "%s\\n" "$out_psk" | grep -qx "wlan0_encmode=4"\n'
   'out3="$(rtl_emit_encryption wlan0 psk2 "-n-dashpass")"\n'
   """printf "%s\\n" "$out3" | grep -qx 'wlan0_passphrase="-n-dashpass"'\n"""
   '! rtl_emit_encryption wlan0 psk2 short77 >/dev/null || exit 1\n'
  )
  r=subprocess.run(['sh','-c',probe],capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stdout+r.stderr)
 def test_v570_rtl8192cd_netifd_repeater_and_multissid_e2e(self):
  wsh=hs.BASE_FILES['lib/netifd/wireless/rtl8192cd.sh']
  # Strip the init_wireless_driver / add_driver lines and drive drv_rtl8192cd_setup with a minimal POSIX harness!
  fn_body=wsh.replace('. /lib/functions.sh\n','').replace('. /lib/netifd/netifd-wireless.sh\n','').replace('init_wireless_driver "$@"\n','').replace('add_driver rtl8192cd\n','')
  with tempfile.TemporaryDirectory() as td:
   root=Path(td)
   netdir=root/'sys_net'
   for iface in ('wlan0','wlan0-va0','wlan0-vxd','wlan1','wlan1-vxd'):
    (netdir/iface).mkdir(parents=True)
   cfgdir=root/'Wireless'
   iflog=root/'ifconfig.log'
   viflog=root/'vifs.log'
   fake_ifcfg=root/'fake_ifconfig'
   fake_ifcfg.write_text(f'#!/bin/sh\necho "$*" >> "{iflog}"\n')
   fake_ifcfg.chmod(0o755)
   fake_uci=root/'uci'
   fake_uci.write_text('#!/bin/sh\ncase "$*" in\n  *network.lan.type) echo bridge ;;\n  *network.wwan.type) echo "" ;;\nesac\n')
   fake_uci.chmod(0o755)
   harness=fn_body.replace('/sys/class/net/',str(netdir)+'/').replace('IFCONFIG=/sbin/ifconfig',f'IFCONFIG="{fake_ifcfg}"').replace('CFGDIR=/tmp/Wireless',f'CFGDIR="{cfgdir}"').replace('[ -L /etc/Wireless ] || [ -e /etc/Wireless ] || ln -s "$CFGDIR" /etc/Wireless',':')
   driver=f"""set -eu
PATH="{root}:$PATH"
lock() {{ return 0; }}
wireless_set_retry() {{ echo "RETRY $*" >> "{viflog}"; }}
wireless_setup_failed() {{ echo "FAIL $*" >> "{viflog}"; }}
wireless_setup_vif_failed() {{ echo "VIF_FAIL $_w_iface $*" >> "{viflog}"; }}
wireless_add_vif() {{ echo "ADD_VIF $1 $2" >> "{viflog}"; }}
wireless_set_up() {{ echo "SET_UP" >> "{viflog}"; }}
json_select() {{ return 0; }}
{harness}
# Scenario 1: Same-Band Universal Repeater + Guest Multi-SSID on wlan0 (STA listed BEFORE APs to test 2-pass ap->sta!)
# Also test bridge multicast_to_unicast=1 -> block_relay=2 on v_ap1 (isolate=0) vs block_relay=1 on v_ap2 (isolate=1)!
json_get_vars() {{
  case "$1" in
    channel) channel=36; htmode=VHT80; country=VN; hwmode=11a; band=""; phy_band=""; phy=wlan0; macaddr=""; beacon_int=100; dtim_period=2; noscan=0 ;;
    mode)
      case "$_cur_vif" in
        v_ap1) mode=ap; ssid="Main-5G"; encryption=psk2; key="pass12345"; hidden=0; isolate=0; maxassoc=0; ifname=""; bssid=""; nat25_disable=""; macclone=0 ;;
        v_ap2) mode=ap; ssid="Guest-5G"; encryption=psk2; key="guest1234"; hidden=0; isolate=1; maxassoc=8; ifname=""; bssid=""; nat25_disable=""; macclone=0 ;;
        v_sta) mode=sta; ssid="Upstream-5G"; encryption=psk2; key="uppass123"; hidden=""; isolate=""; maxassoc=""; ifname=""; bssid="AA:BB:CC:11:22:33"; nat25_disable=""; macclone=0 ;;
      esac
      ;;
  esac
}}
json_get_var() {{
  case "$2" in
    isolate)
      case "$_cur_vif" in
        v_ap2) eval "$1=1" ;;
        *) eval "$1=0" ;;
      esac
      ;;
    *) eval "$1=''" ;;
  esac
}}
json_get_values() {{
  if [ "$_cur_vif" = "v_sta" ]; then eval "$1=wwan"; else eval "$1=lan"; fi
}}
for_each_interface() {{
  local want="$1" fn="$2" m
  for _cur_vif in v_sta v_ap1 v_ap2; do
    _w_iface="$_cur_vif"
    case "$_cur_vif" in
      v_sta) m=sta; network_bridge="" ;;
      *) m=ap; network_bridge="br-lan" ;;
    esac
    if [ -n "$want" ]; then
      _wireless_set_brsnoop_isolation 1
      case " $want " in
        *" $m "*) ;;
        *) continue ;;
      esac
    fi
    "$fn" "$_cur_vif"
  done
}}
drv_rtl8192cd_setup radio0
# Scenario 2: Bridged STA directly in lan (auto NAT2.5 ON -> nat25_disable=0) on wlan1
json_get_vars() {{
  case "$1" in
    channel) channel=auto; htmode=HT20; country=US; hwmode=11g; band=""; phy_band=""; phy=wlan1; macaddr=""; beacon_int=""; dtim_period=""; noscan=0 ;;
    mode) mode=sta; ssid="Home-2G"; encryption=psk2; key="home12345"; hidden=""; isolate=""; maxassoc=""; ifname=""; bssid=""; nat25_disable=""; macclone=0 ;;
  esac
}}
json_get_values() {{ eval "$1=lan"; }}
for_each_interface() {{
  local want="$1" fn="$2"
  _cur_vif=v_sta_br; _w_iface=v_sta_br; network_bridge="br-lan"
  if [ -n "$want" ]; then
    _wireless_set_brsnoop_isolation 0
    case " $want " in *" sta "*) ;; *) return 0 ;; esac
  fi
  "$fn" "$_cur_vif"
}}
drv_rtl8192cd_setup radio1
"""
   r=subprocess.run(['sh','-c',driver],capture_output=True,text=True)
   self.assertEqual(r.returncode,0,r.stdout+r.stderr)
   self.assertEqual((cfgdir.stat().st_mode & 0o777), 0o700)
   self.assertEqual(((cfgdir/'RTL8192CD.dat').stat().st_mode & 0o777), 0o600)
   dat=(cfgdir/'RTL8192CD.dat').read_text()
   for tok in (
    'wlan0_opmode=16','wlan0_ssid="Main-5G"','wlan0_block_relay=2','wlan0_vap_enable=1','wlan0_802_1x=1','wlan0_regdomain=15','wlan0_country2reg=0',
    'wlan0-va0_opmode=16','wlan0-va0_ssid="Guest-5G"','wlan0-va0_block_relay=1','wlan0-va0_stanum=8','wlan0-va0_band=76','wlan0-va0_countrystr=VN','wlan0-va0_regdomain=15','wlan0-va0_use40M=2','wlan0-va0_ampdu=1','wlan0-va0_bcnint=100','wlan0-va0_dtimperiod=2','wlan0-va0_802_1x=1',
    'wlan0-vxd_opmode=8','wlan0-vxd_ssid="Upstream-5G"','wlan0-vxd_bssid2join=aabbcc112233','wlan0-vxd_nat25_disable=1','wlan0-vxd_countrystr=VN','wlan0-vxd_regdomain=15','wlan0-vxd_country2reg=0','wlan0-vxd_coexist=0','wlan0-vxd_ampdu=1','wlan0-vxd_802_1x=1',
    'wlan1_opmode=8','wlan1_channel=0','wlan1_ssid="Home-2G"','wlan1_bssid2join=000000000000','wlan1_nat25_disable=0','wlan1_vap_enable=0','wlan1_802_1x=1',
   ):
    self.assertIn(tok,dat)
   vifs=viflog.read_text()
   for tok in ('ADD_VIF v_ap1 wlan0','ADD_VIF v_ap2 wlan0-va0','ADD_VIF v_sta wlan0-vxd','ADD_VIF v_sta_br wlan1'):
    self.assertIn(tok,vifs)
   calls=iflog.read_text().splitlines()
   # Verify ordered down (vxd/va0 before wlan0) and ordered up (wlan0 before va0 & vxd)!
   self.assertLess(calls.index('wlan0-vxd down'),calls.index('wlan0 down'))
   self.assertLess(calls.index('wlan0-va0 down'),calls.index('wlan0 down'))
   self.assertLess(calls.index('wlan0 up'),calls.index('wlan0-va0 up'))
   self.assertLess(calls.index('wlan0 up'),calls.index('wlan0-vxd up'))
   # Scenario 3: Open AP + BSSID-only STA + Negative checks + Orphan VAP NO_ROOT_VIF + 0-VIF clean SET_UP (no retry_setup_failed wedge!)
   neglog=root/'neg.log'
   driver_s3=f"""set -eu
PATH="{root}:$PATH"
lock() {{ return 0; }}
wireless_set_retry() {{ echo "RETRY $*" >> "{neglog}"; }}
wireless_setup_failed() {{ echo "FAIL $*" >> "{neglog}"; }}
wireless_setup_vif_failed() {{ echo "VIF_FAIL $_w_iface $*" >> "{neglog}"; }}
wireless_add_vif() {{ echo "ADD_VIF $1 $2" >> "{neglog}"; }}
wireless_set_up() {{ echo "SET_UP" >> "{neglog}"; }}
json_select() {{ return 0; }}
{harness}
# 3a: Open AP on wlan0 (must clear 802_1x=0 & block_relay=0 when multicast_to_unicast=0) + BSSID-only STA on wlan1 (wlan1_ssid=ANY)
json_get_vars() {{
  case "$1" in
    channel) channel=36; htmode=VHT80; country=US; hwmode=11a; band=""; phy_band=""; phy=wlan0; macaddr=""; beacon_int=""; dtim_period=""; noscan=0 ;;
    mode) mode=ap; ssid="Open-5G"; encryption=none; key=""; hidden=0; isolate=0; maxassoc=0; ifname=""; bssid=""; nat25_disable=""; macclone=0 ;;
  esac
}}
json_get_var() {{ eval "$1=''"; }}
json_get_values() {{ eval "$1=lan"; }}
for_each_interface() {{
  local want="$1" fn="$2"
  _cur_vif=v_open; _w_iface=v_open; network_bridge="br-lan"
  if [ -n "$want" ]; then
    _wireless_set_brsnoop_isolation 0
    case " $want " in *" ap "*) ;; *) return 0 ;; esac
  fi
  "$fn" "$_cur_vif"
}}
drv_rtl8192cd_setup radio0
json_get_vars() {{
  case "$1" in
    channel) channel=6; htmode=HT20; country=US; hwmode=11g; band=""; phy_band=""; phy=wlan1; macaddr=""; beacon_int=""; dtim_period=""; noscan=0 ;;
    mode) mode=sta; ssid=""; encryption=none; key=""; hidden=""; isolate=""; maxassoc=""; ifname=""; bssid="AA:BB:CC:DD:EE:FF"; nat25_disable=""; macclone=0 ;;
  esac
}}
for_each_interface() {{
  local want="$1" fn="$2"
  _cur_vif=v_bssid_sta; _w_iface=v_bssid_sta; network_bridge=""
  if [ -n "$want" ]; then
    case " $want " in *" sta "*) ;; *) return 0 ;; esac
  fi
  "$fn" "$_cur_vif"
}}
drv_rtl8192cd_setup radio1
cp "{cfgdir}/RTL8192CD.dat" "{cfgdir}/after_3a.dat"
# 3b: BAD_PHY rejected
json_get_vars() {{ channel=36; htmode=VHT80; country=US; hwmode=11a; band=""; phy_band=""; phy="../evil"; macaddr=""; beacon_int=""; dtim_period=""; noscan=0; }}
! drv_rtl8192cd_setup radio0 || exit 1
# 3c: BAD_CHANNEL rejected
json_get_vars() {{ channel="36$(printf '\\n')wlan0_encmode=0"; htmode=VHT80; country=US; hwmode=11a; band=""; phy_band=""; phy=wlan0; macaddr=""; beacon_int=""; dtim_period=""; noscan=0; }}
! drv_rtl8192cd_setup radio0 || exit 1
# 3d: BAD_IFNAME and BAD_SSID (>32 bytes) -> 0 valid VIFs -> MUST cleanly SET_UP without retry_setup_failed!
: > "{neglog}.zero"
wireless_set_retry() {{ echo "RETRY $*" >> "{neglog}.zero"; }}
wireless_setup_failed() {{ echo "FAIL $*" >> "{neglog}.zero"; }}
wireless_setup_vif_failed() {{ echo "VIF_FAIL $_w_iface $*" >> "{neglog}.zero"; }}
wireless_set_up() {{ echo "SET_UP" >> "{neglog}.zero"; }}
json_get_vars() {{
  case "$1" in
    channel) channel=36; htmode=VHT80; country=US; hwmode=11a; band=""; phy_band=""; phy=wlan0; macaddr=""; beacon_int=""; dtim_period=""; noscan=0 ;;
    mode)
      case "$_cur_vif" in
        v_bad_if) mode=ap; ssid="Valid"; encryption=none; key=""; hidden=0; isolate=0; maxassoc=0; ifname="eth0"; bssid=""; nat25_disable=""; macclone=0 ;;
        v_long_ssid) mode=ap; ssid="123456789012345678901234567890123"; encryption=none; key=""; hidden=0; isolate=0; maxassoc=0; ifname=""; bssid=""; nat25_disable=""; macclone=0 ;;
      esac
      ;;
  esac
}}
for_each_interface() {{
  local want="$1" fn="$2"
  for _cur_vif in v_bad_if v_long_ssid; do
    _w_iface="$_cur_vif"; network_bridge=""
    if [ -n "$want" ]; then
      case " $want " in *" ap "*) ;; *) continue ;; esac
    fi
    "$fn" "$_cur_vif" || true
  done
}}
drv_rtl8192cd_setup radio0
# 3e: Orphan explicit secondary VAP (wlan0-va0 with NO root wlan0) -> NO_ROOT_VIF + clean SET_UP, zero wlan0_ written
json_get_vars() {{
  case "$1" in
    channel) channel=36; htmode=VHT80; country=US; hwmode=11a; band=""; phy_band=""; phy=wlan0; macaddr=""; beacon_int=""; dtim_period=""; noscan=0 ;;
    mode) mode=ap; ssid="OrphanGuest"; encryption=none; key=""; hidden=0; isolate=0; maxassoc=0; ifname="wlan0-va0"; bssid=""; nat25_disable=""; macclone=0 ;;
  esac
}}
for_each_interface() {{
  local want="$1" fn="$2"
  _cur_vif=v_orphan; _w_iface=v_orphan; network_bridge=""
  if [ -n "$want" ]; then
    case " $want " in *" ap "*) ;; *) return 0 ;; esac
  fi
  "$fn" "$_cur_vif" || true
}}
drv_rtl8192cd_setup radio0
"""
   r3=subprocess.run(['sh','-c',driver_s3],capture_output=True,text=True)
   self.assertEqual(r3.returncode,0,r3.stdout+r3.stderr)
   dat3a=(cfgdir/'after_3a.dat').read_text()
   self.assertIn('wlan0_encmode=0',dat3a)
   self.assertIn('wlan0_802_1x=0',dat3a)
   self.assertIn('wlan0_block_relay=0',dat3a)
   self.assertIn('wlan1_ssid=ANY',dat3a)
   self.assertIn('wlan1_bssid2join=aabbccddeeff',dat3a)
   self.assertEqual([ln for ln in dat3a.splitlines() if ln.startswith('wlan1_coexist=')][-1],'wlan1_coexist=0')
   dat3=(cfgdir/'RTL8192CD.dat').read_text()
   self.assertNotIn('wlan0_',dat3)
   self.assertIn('wlan1_ssid=ANY',dat3)
   neg=neglog.read_text()
   for tok in ('FAIL BAD_PHY','FAIL BAD_CHANNEL'):
    self.assertIn(tok,neg)
   zlog=(root/'neg.log.zero').read_text()
   for tok in ('VIF_FAIL v_bad_if BAD_IFNAME','VIF_FAIL v_long_ssid BAD_SSID','VIF_FAIL v_orphan NO_ROOT_VIF','SET_UP'):
    self.assertIn(tok,zlog)
   self.assertNotIn('RETRY',zlog)
   self.assertTrue(all(not ln.startswith('FAIL ') for ln in zlog.splitlines()),zlog)
 def test_v564_reset_button_and_survey_redaction(self):
  rbtn=hs.BASE_FILES['etc/rc.button/reset']
  # Short press (<3s) must NOT invoke reboot; >=3s released invokes reboot cleanly.
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);log=root/'calls.log'
   (root/'logger').write_text(f'#!/bin/sh\necho "logger $*" >> "{log}"\n');(root/'logger').chmod(0o755)
   (root/'sync').write_text(f'#!/bin/sh\necho "sync" >> "{log}"\n');(root/'sync').chmod(0o755)
   (root/'reboot').write_text(f'#!/bin/sh\necho "reboot" >> "{log}"\n');(root/'reboot').chmod(0o755)
   env={'PATH':f'{root}:/usr/bin:/bin','ACTION':'released','SEEN':'1'}
   r1=subprocess.run(['sh','-c',rbtn],env=env,capture_output=True,text=True)
   self.assertEqual(r1.returncode,0,r1.stderr)
   self.assertNotIn('reboot',log.read_text())
   env['SEEN']='4'
   r2=subprocess.run(['sh','-c',rbtn],env=env,capture_output=True,text=True)
   self.assertEqual(r2.returncode,0,r2.stderr)
   self.assertIn('reboot',log.read_text())
  # Verify rsd0614-survey sed redaction handles escaped quotes and extended secret keys (no \x01 SOH bug).
  s=hs.BASE_FILES['usr/sbin/rsd0614-survey']
  self.assertNotIn('\x01',s)
  self.assertNotIn('awk \'{printf "vm.min_free_kbytes=%s\n"',s)
  self.assertIn('passphrase|psk|wepkey|key=|secret|password',s)
  sed_m=re.search(r"ubus call network\.wireless status[^\n]*sed -E '([^']+)'",s)
  self.assertIsNotNone(sed_m)
  red=subprocess.run(['sed','-E',sed_m.group(1)],input='{"ssid": "test", "key": "rsd\\"0614secret", "password": "pw1"}\n',capture_output=True,text=True)
  self.assertEqual(red.returncode,0,red.stderr)
  self.assertEqual(red.stdout,'{"ssid": "test", "key": "REDACTED", "password": "REDACTED"}\n')
 def test_v565_survey_flash_layout_and_diag_fixes(self):
  s=hs.BASE_FILES['usr/sbin/rsd0614-survey']
  for bad in ('[:print:]','brctl showmacs','/proc/bus/input/devices','pgrep -a uhttpd'):
   self.assertNotIn(bad,s)
  for req in ("tr -cd '\\040-\\176\\n'",'mtd2ro_cr6c_end=','mtd2ro_cr6c_end_m2_32=','mtd2ro_squashfs_sb=','mtd2ro_sq_end_tail32=','mtd2ro_post_sq_pad4k=','mtd0ro_stage2_sig=','6e696365','scan4k off=','mtd2ro_last_non_ff_tail32=','rtl8822b','factory RF','ampdu shortGI20M shortGI40M shortGI80M countrystr regdomain','nat25_disable vap_enable','thermal|chipVersion','=== IWINFO ===','NET_SUBNET_CONFLICT_CHECK','NET_BRIDGE_MCAST_TO_UCAST','NET_FIREWALL_FILTER_IPV6','BUTTON_HOTPLUG_AND_GPIO','gpio_button_hotplug'):
   self.assertIn(req,s)
  # Execute the exact POSIX sh cr6c-end arithmetic, octal tr filter, and logread EAPOL KEY preservation regex
  probe=(
   'set -eu\n'
   'm2_hdr="6372366380a000000003000000256c02"\n'
   'hdr_hex="${m2_hdr#????????????????????????}"\n'
   'hdr_len=$(( 0x$hdr_hex ))\n'
   'cr6c_end=$(( 16 + hdr_len ))\n'
   'cr6c_align4=$(( (cr6c_end + 3) & ~3 ))\n'
   'scan_off=$(( cr6c_end & ~4095 ))\n'
   'test "$hdr_hex" = "00256c02"\n'
   'test "$cr6c_end" -eq 2452498\n'
   'test "$cr6c_align4" -eq 2452500\n'
   'test "$scan_off" -eq 2449408\n'
   'tok="$(printf "\\000\\377RTL8197F-VG\\000BH25Q64\\377" | tr -cd "\\040-\\176\\n" | grep -Eo "BH25Q64|RTL8197F-VG" | sort -u | tr "\\n" " ")"\n'
   'test "$tok" = "BH25Q64 RTL8197F-VG "\n'
   'lr="$(printf "===========(RX)EAPOL KEY===========\\nsecret=abc\\nkey=mysecret\\npsk=1234\\nnormal line\\n" | grep -Eiv \'passphrase|psk_key|psk=|wepkey|password|secret|token|(^|[^A-Za-z])key[0-9]?=[^=]\')"\n'
   'printf "%s\\n" "$lr" | grep -qF "EAPOL KEY"\n'
   'printf "%s\\n" "$lr" | grep -qF "normal line"\n'
   '! printf "%s\\n" "$lr" | grep -q "mysecret" || exit 1\n'
  )
  r=subprocess.run(['sh','-c',probe],capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stdout+r.stderr)
 def test_v573_subnet_conflict_hotplug_and_nice_squashfs_decoder(self):
  hp_body=hs.BASE_FILES['etc/hotplug.d/iface/35-rsd0614-subnet-check']
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);hp=root/'35-rsd0614-subnet-check';hp.write_text(hp_body)
   log=root/'log.txt';ucilog=root/'uci.txt';reloadlog=root/'reload.txt';sleeplog=root/'sleep.txt'
   lanf=root/'lan.val';wanf=root/'wan.val';otherf=root/'other.val';autof=root/'auto.val';ignf=root/'ign.val';rbf=root/'rb.cnt';rbexpf=root/'rb.exp';lockdir=root/'reip.lock';dnsconf=root/'dnsmasq.conf.mock'
   (root/'logger').write_text(f'#!/bin/sh\necho "$*" >> "{log}"\n');(root/'logger').chmod(0o755)
   (root/'ip').write_text(
    f'#!/bin/sh\ncase "$*" in\n'
    f'  *"dev br-lan"*) while IFS= read -r l; do echo "5: br-lan    inet $l scope global br-lan"; done < "{lanf}" ;;\n'
    f'  *"dev wlan0-vxd"*) while IFS= read -r w; do echo "9: wlan0-vxd    inet $w scope global wlan0-vxd"; done < "{wanf}" ;;\n'
    f'  *"dev pppoe-wan"*) while IFS= read -r w; do echo "10: pppoe-wan    inet $w peer 10.0.0.1/32 scope global pppoe-wan"; done < "{wanf}" ;;\n'
    f'  *"show scope global"*) while IFS= read -r l; do echo "5: br-lan    inet $l scope global br-lan"; done < "{lanf}"; '
    f'    while IFS= read -r w; do echo "9: wlan0-vxd    inet $w scope global wlan0-vxd"; done < "{wanf}"; '
    f'    if [ -s "{otherf}" ]; then while IFS= read -r o; do echo "8: eth0.1    inet $o scope global eth0.1"; done < "{otherf}"; fi ;;\n'
    f'esac\n'
   );(root/'ip').chmod(0o755)
   (root/'uci').write_text(f'#!/bin/sh\nif [ "$2" = "get" ]; then\n  case "$3" in\n    dhcp.*.ignore) cat "{ignf}" 2>/dev/null || true ;;\n    *) cat "{autof}" ;;\n  esac\nelse\n  echo "$*" >> "{ucilog}"\nfi\n');(root/'uci').chmod(0o755)
   # Replace /etc/init.d/*, /sbin/wifi up, and /var/etc/dnsmasq.conf.* with local paths so tests never touch host state
   hp_test=root/'35-test'
   hp_test.write_text(
    hp_body
    .replace('/etc/init.d/network reload >/dev/null 2>&1',f'echo NET_RELOAD >> "{reloadlog}"')
    .replace('/etc/init.d/dnsmasq reload >/dev/null 2>&1',f'echo DNSMASQ_RELOAD >> "{reloadlog}"')
    .replace('/sbin/wifi up >/dev/null 2>&1',f'echo WIFI_UP >> "{reloadlog}"')
    .replace('/var/etc/dnsmasq.conf.*',str(dnsconf))
   )
   def run_hp(lan,wan,auto='0',ign='0',action='ifup',iface='wwan',dev='wlan0-vxd',delay='0',wait_ip='0',extra_path=None,other='',ifupd='',dns_text=None):
    for p in (log,ucilog,reloadlog,sleeplog,dnsconf):p.unlink(missing_ok=True)
    if lockdir.exists():shutil.rmtree(lockdir)
    lanf.write_text(lan+'\n');wanf.write_text(wan+'\n');otherf.write_text((other+'\n') if other else '');autof.write_text(auto+'\n');ignf.write_text(ign+'\n')
    if dns_text is not None:dnsconf.write_text(dns_text)
    path_str=(f'{extra_path}:' if extra_path else '')+f'{root}:/usr/bin:/bin'
    env={'PATH':path_str,'ACTION':action,'INTERFACE':iface,'DEVICE':dev,'RSD0614_REIP_DELAY':delay,'RSD0614_REIP_WAIT':wait_ip,'RSD0614_REIP_LOCK':str(lockdir)}
    if ifupd:env['IFUPDATE_ADDRESSES']=ifupd
    r=subprocess.run(['sh','-c',f'. "{hp_test}"; wait; echo AFTER_SOURCE'],env=env,capture_output=True,text=True)
    self.assertEqual(r.returncode,0,r.stderr)
    self.assertIn('AFTER_SOURCE',r.stdout)
    return (log.read_text() if log.exists() else ''),(ucilog.read_text() if ucilog.exists() else ''),(reloadlog.read_text() if reloadlog.exists() else '')
   # 1. Classic 192.168.1.1/24 vs 192.168.1.30/24 collision (default auto=0: logs conflict, does NOT renumber)
   lg,uc,rl=run_hp('192.168.1.1/24','192.168.1.30/24',auto='0')
   self.assertIn('SUBNET CONFLICT: wwan (wlan0-vxd 192.168.1.30/24) overlaps br-lan (192.168.1.1/24)',lg)
   self.assertEqual(uc,'');self.assertEqual(rl,'')
   # 2. High-MSB /32 overlap & BusyBox PPPoE peer without /prefix (defaults to /32)
   lg32,_,_=run_hp('192.168.1.1/32','192.168.1.1/24',auto='0')
   self.assertIn('SUBNET CONFLICT:',lg32)
   lgppp,_,_=run_hp('192.168.1.1/24','192.168.1.50',auto='0',iface='wan',dev='pppoe-wan')
   self.assertIn('SUBNET CONFLICT: wan (pppoe-wan 192.168.1.50) overlaps br-lan (192.168.1.1/24)',lgppp)
   # 3. Disjoint subnet -> silent when ignore=0; late-up ignore=1 reloads ONLY if dnsmasq lacks no-dhcp-interface=wlan0-vxd
   lg_ok,uc_ok,rl_ok=run_hp('192.168.8.1/24','192.168.1.30/24',auto='1',ign='0')
   self.assertEqual(lg_ok,'');self.assertEqual(uc_ok,'');self.assertEqual(rl_ok,'')
   lg_ig,uc_ig,rl_ig=run_hp('192.168.8.1/24','192.168.1.30/24',auto='0',ign='1',dns_text='interface=br-lan\n')
   self.assertIn('dnsmasq missing ignore rule for wwan (wlan0-vxd)',lg_ig)
   self.assertIn('DNSMASQ_RELOAD',rl_ig);self.assertEqual(uc_ig,'')
   lg_ig2,uc_ig2,rl_ig2=run_hp('192.168.8.1/24','192.168.1.30/24',auto='0',ign='1',dns_text='no-dhcp-interface=wlan0-vxd\n')
   self.assertEqual(lg_ig2,'');self.assertEqual(rl_ig2,'');self.assertEqual(uc_ig2,'')
   # 4. Opt-in auto_renumber_on_conflict=1 -> switches 192.168.1.1 to 192.168.8.1, reloads network+dnsmasq+wifi sequentially, releases lockdir
   lg_r,uc_r,rl_r=run_hp('192.168.1.1/24','192.168.1.30/24',auto='1')
   self.assertIn('switched network.lan.ipaddr to 192.168.8.1',lg_r)
   self.assertIn('network.lan.ipaddr=192.168.8.1',uc_r)
   self.assertEqual(rl_r.splitlines(),['NET_RELOAD','DNSMASQ_RELOAD','WIFI_UP'])
   self.assertFalse(lockdir.exists())
   # 4b. U6: ACTION=ifupdate without IFUPDATE_ADDRESSES is ignored; with IFUPDATE_ADDRESSES=1 renumbers cleanly
   lg_iu0,uc_iu0,_=run_hp('192.168.1.1/24','192.168.1.30/24',auto='1',action='ifupdate',ifupd='')
   self.assertEqual(lg_iu0,'');self.assertEqual(uc_iu0,'')
   lg_iu1,uc_iu1,_=run_hp('192.168.1.1/24','192.168.1.30/24',auto='1',action='ifupdate',ifupd='1')
   self.assertIn('network.lan.ipaddr=192.168.8.1',uc_iu1)
   # 5. Upstream 192.168.8.x -> picks 192.168.9.1; supernet 192.168.0.0/16 -> picks 10.61.4.1; dual-uplink -> skips eth0.1 8.x and picks 192.168.9.1; non-/24 LAN 192.168.1.1/16 -> picks 10.61.4.1
   lg_r9,uc_r9,_=run_hp('192.168.8.1/24','192.168.8.50/24',auto='1')
   self.assertIn('switched network.lan.ipaddr to 192.168.9.1',lg_r9)
   self.assertIn('network.lan.ipaddr=192.168.9.1',uc_r9)
   lg_r10,uc_r10,_=run_hp('192.168.1.1/24','192.168.0.50/16',auto='1')
   self.assertIn('switched network.lan.ipaddr to 10.61.4.1',lg_r10)
   self.assertIn('network.lan.ipaddr=10.61.4.1',uc_r10)
   _,uc_dual,_=run_hp('192.168.1.1/24','192.168.1.30/24',auto='1',other='192.168.8.5/24')
   self.assertIn('network.lan.ipaddr=192.168.9.1',uc_dual)
   _,uc_lan16,_=run_hp('192.168.1.1/16','192.168.1.30/24',auto='1')
   self.assertIn('network.lan.ipaddr=10.61.4.1',uc_lan16)
   # 5b. Live PID lock blocks duplicate; dead stale PID AND pidless lockdir are auto-recovered via atomic PID file
   stubs=root/'stubs';stubs.mkdir()
   (stubs/'sleep').write_text(f'#!/bin/sh\necho "sleep $1" >> "{sleeplog}"\nif [ -n "$FLIP_LAN_ON_SLEEP" ]; then echo "$FLIP_LAN_ON_SLEEP" > "{lanf}"; fi\n');(stubs/'sleep').chmod(0o755)
   (stubs/'ubus').write_text(f'#!/bin/sh\nc=$(cat "{rbf}" 2>/dev/null || echo 0)\nexp=$(cat "{rbexpf}" 2>/dev/null || echo 9999999999)\nif [ "$c" -gt 0 ]; then echo $((c-1)) > "{rbf}"; echo \'{{"values":{{"rollback":{{"token":"tok123","timeout":\'$exp\'}}}}}}\'; else echo \'{{"values":{{}}}}\'; fi\n');(stubs/'ubus').chmod(0o755)
   (stubs/'jsonfilter').write_text('#!/bin/sh\ncase "$2" in\n  *token*) grep -o "tok123" || true ;;\n  *timeout*) sed -n \'s/.*"timeout":\\([0-9]*\\).*/\\1/p\' ;;\nesac\n');(stubs/'jsonfilter').chmod(0o755)
   for p in (log,ucilog,reloadlog,sleeplog):p.unlink(missing_ok=True)
   lockdir.mkdir();(lockdir/'pid').write_text(f'{os.getpid()}\n')
   lanf.write_text('192.168.1.1/24\n');wanf.write_text('192.168.1.30/24\n');otherf.write_text('');autof.write_text('1\n');ignf.write_text('0\n')
   r_dup=subprocess.run(['sh','-c',f'. "{hp_test}"'],env={'PATH':f'{stubs}:{root}:/usr/bin:/bin','ACTION':'ifup','INTERFACE':'wwan','DEVICE':'wlan0-vxd','RSD0614_REIP_DELAY':'0','RSD0614_REIP_WAIT':'0','RSD0614_REIP_LOCK':str(lockdir)},capture_output=True,text=True)
   self.assertEqual(r_dup.returncode,0,r_dup.stderr)
   self.assertFalse(ucilog.exists())
   (lockdir/'pid').write_text('999999\n')
   r_stale=subprocess.run(['sh','-c',f'. "{hp_test}"'],env={'PATH':f'{stubs}:{root}:/usr/bin:/bin','ACTION':'ifup','INTERFACE':'wwan','DEVICE':'wlan0-vxd','RSD0614_REIP_DELAY':'0','RSD0614_REIP_WAIT':'0','RSD0614_REIP_LOCK':str(lockdir)},capture_output=True,text=True)
   self.assertEqual(r_stale.returncode,0,r_stale.stderr)
   self.assertIn('network.lan.ipaddr=192.168.8.1',ucilog.read_text())
   self.assertFalse(lockdir.exists())
   # Pidless abandoned lockdir recovers after 1s grace wait instead of deadlocking forever
   for p in (log,ucilog,reloadlog,sleeplog):p.unlink(missing_ok=True)
   lockdir.mkdir()
   r_pidless=subprocess.run(['sh','-c',f'. "{hp_test}"'],env={'PATH':f'{stubs}:{root}:/usr/bin:/bin','ACTION':'ifup','INTERFACE':'wwan','DEVICE':'wlan0-vxd','RSD0614_REIP_DELAY':'0','RSD0614_REIP_WAIT':'0','RSD0614_REIP_LOCK':str(lockdir)},capture_output=True,text=True)
   self.assertEqual(r_pidless.returncode,0,r_pidless.stderr)
   self.assertIn('sleep 1',sleeplog.read_text())
   self.assertIn('network.lan.ipaddr=192.168.8.1',ucilog.read_text())
   self.assertFalse(lockdir.exists())
   # Backgrounded deferred subshell + atomic $! PID write executes cleanly and releases lockdir
   for p in (log,ucilog,reloadlog,sleeplog):p.unlink(missing_ok=True)
   rbf.write_text('0\n')
   r_bg=subprocess.run(['sh','-c',f'. "{hp_test}"; wait'],env={'PATH':f'{stubs}:{root}:/usr/bin:/bin','ACTION':'ifup','INTERFACE':'wwan','DEVICE':'wlan0-vxd','RSD0614_REIP_DELAY':'5','RSD0614_REIP_WAIT':'0','RSD0614_REIP_LOCK':str(lockdir)},capture_output=True,text=True)
   self.assertEqual(r_bg.returncode,0,r_bg.stderr)
   self.assertIn('sleep 5',sleeplog.read_text())
   self.assertIn('network.lan.ipaddr=192.168.8.1',ucilog.read_text())
   self.assertFalse(lockdir.exists())
   # 5c. Deferred path: waits for LuCI ubus rollback.token to clear (respecting rollback.timeout), re-checks live state, and aborts if LAN moved
   for p in (log,ucilog,reloadlog,sleeplog):p.unlink(missing_ok=True)
   lanf.write_text('192.168.1.1/24\n');wanf.write_text('192.168.1.30/24\n');autof.write_text('1\n');ignf.write_text('0\n');rbf.write_text('2\n');rbexpf.write_text('9999999999\n');lockdir.mkdir()
   r_rb=subprocess.run(['sh','-c',f'. "{hp_test}"; rsd0614_reip 45 wlan0-vxd "{lockdir}"'],env={'PATH':f'{stubs}:{root}:/usr/bin:/bin','ACTION':'noop','RSD0614_REIP_WAIT':'0'},capture_output=True,text=True)
   self.assertEqual(r_rb.returncode,0,r_rb.stderr)
   self.assertEqual(sleeplog.read_text().splitlines(),['sleep 45','sleep 5','sleep 5'])
   self.assertIn('network.lan.ipaddr=192.168.8.1',ucilog.read_text())
   self.assertFalse(lockdir.exists())
   # Expired rollback.timeout breaks immediately without extra 5s waits
   for p in (log,ucilog,reloadlog,sleeplog):p.unlink(missing_ok=True)
   lanf.write_text('192.168.1.1/24\n');wanf.write_text('192.168.1.30/24\n');autof.write_text('1\n');rbf.write_text('5\n');rbexpf.write_text('1\n');lockdir.mkdir()
   r_exp=subprocess.run(['sh','-c',f'. "{hp_test}"; rsd0614_reip 45 wlan0-vxd "{lockdir}"'],env={'PATH':f'{stubs}:{root}:/usr/bin:/bin','ACTION':'noop','RSD0614_REIP_WAIT':'0'},capture_output=True,text=True)
   self.assertEqual(r_exp.returncode,0,r_exp.stderr)
   self.assertEqual(sleeplog.read_text().splitlines(),['sleep 45'])
   self.assertIn('network.lan.ipaddr=192.168.8.1',ucilog.read_text())
   self.assertFalse(lockdir.exists())
   # Post-sleep abort if user moved LAN to 10.0.0.1/24 during the 45s window
   for p in (log,ucilog,reloadlog,sleeplog):p.unlink(missing_ok=True)
   lanf.write_text('192.168.1.1/24\n');wanf.write_text('192.168.1.30/24\n');autof.write_text('1\n');rbf.write_text('0\n');lockdir.mkdir()
   r_ab=subprocess.run(['sh','-c',f'. "{hp_test}"; rsd0614_reip 45 wlan0-vxd "{lockdir}"'],env={'PATH':f'{stubs}:{root}:/usr/bin:/bin','ACTION':'noop','RSD0614_REIP_WAIT':'0','FLIP_LAN_ON_SLEEP':'10.0.0.1/24'},capture_output=True,text=True)
   self.assertEqual(r_ab.returncode,0,r_ab.stderr)
   self.assertFalse(ucilog.exists())
   self.assertFalse(lockdir.exists())
  # 6. Verify exact SquashFS 4.0 "nice" 96B superblock awk decoder, mtd0ro line-boundary scan, and PPPoE/multi-LAN conflict check extracted from rsd0614-survey
  s=hs.BASE_FILES['usr/sbin/rsd0614-survey']
  m_awk=re.search(r"sq_meta=\"\$\(printf \"%s\\n\" \"\$sb96\" \| awk -v base=\"\$cr6c_end\" '(.*?)'\)\"",s,re.S)
  self.assertIsNotNone(m_awk)
  sb=bytearray(96)
  sb[0:4]=b'nice'
  struct.pack_into('<IIIIHHHHHHQQQQQ',sb,4,916,0x5f4e6d21,131072,22,4,17,0x00c0,1,4,0,0,4567890,0,0,4500000)
  ar=subprocess.run(['awk','-v','base=2452498',m_awk.group(1)],input=sb.hex()+'\n',capture_output=True,text=True)
  self.assertEqual(ar.returncode,0,ar.stderr)
  for tok in ('magic=6e696365','ver=4.0','comp=4','bsize=131072','blog=17','inodes=916','frags=22','flags=0x00c0','bytes_used=4567890(0x45b352)','itbl=0x44aa20','sq_end=7020388(0x6b1f64)'):
   self.assertIn(tok,ar.stdout)
  m_st2=re.search(r"m0_stage2=\"\$\(dd if=/dev/mtd0ro bs=65536 count=2 2>/dev/null \| hexdump -v -e '16/1 \"%02x\" \"\\n\"' \| awk '(.*?)' \|\| true\)\"",s,re.S)
  self.assertIsNotNone(m_st2)
  # Crossing byte 14..16 (0x0e -> gzip) and byte 15..17 (0x0f -> lzma)
  r_gz=subprocess.run(['awk',m_st2.group(1)],input=('00'*14+'1f8b\n'+'08'+'00'*15+'\n'),capture_output=True,text=True)
  self.assertEqual(r_gz.stdout,'gzip@0xe',r_gz.stderr)
  r_lz=subprocess.run(['awk',m_st2.group(1)],input=('00'*15+'5d\n'+'0000'+'00'*14+'\n'),capture_output=True,text=True)
  self.assertEqual(r_lz.stdout,'lzma@0xf',r_lz.stderr)
  m_sc=re.search(r"ip -4 -o addr show scope global 2>/dev/null \| awk '(.*?)' \|\| true",s,re.S)
  self.assertIsNotNone(m_sc)
  sc_in='5: br-lan    inet 192.168.1.1/24 brd 192.168.1.255 scope global br-lan\n5: br-lan    inet 10.9.0.1/24 scope global br-lan\n9: pppoe-wan    inet 192.168.1.50 peer 10.0.0.1/32 scope global pppoe-wan\n'
  r_sc=subprocess.run(['awk',m_sc.group(1)],input=sc_in,capture_output=True,text=True)
  self.assertIn('SUBNET_CONFLICT dev=pppoe-wan(192.168.1.50) overlaps br-lan(192.168.1.1/24)',r_sc.stdout)
  self.assertIn('if ip6tables -S >/dev/null 2>&1; then',s)
 def test_v563_dropbear_start_deferred_idempotent(self):
  sh_text=(ROOT/'build-rsd0614-initramfs.sh').read_text()
  m=re.search(r'python3 - "\$OPENWRT_DIR/package/network/services/dropbear/files/dropbear\.init" <<\'PY\'\n(.*?)\nPY\n',sh_text,re.S)
  self.assertIsNotNone(m)
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);db=root/'dropbear.init';db.write_text('#!/bin/sh /etc/rc.common\n\nSTART=19\nSTOP=50\n')
   patcher=root/'patch_db.py';patcher.write_text(m.group(1)+'\n')
   for _ in range(2):
    r=subprocess.run(['python3',str(patcher),str(db)],capture_output=True,text=True)
    self.assertEqual(r.returncode,0,r.stdout+r.stderr)
   self.assertIn('\nSTART=98\n',db.read_text());self.assertNotIn('\nSTART=19\n',db.read_text())
 def test_rtl_giwname_and_luci_wireless_js_patcher(self):
  c_src=r"""#include <assert.h>
#include <stdio.h>
#include <string.h>
#define IFNAMSIZ 16
#define WIRELESS_11B 1
#define WIRELESS_11G 2
#define WIRELESS_11A 4
#define WIRELESS_11N 8
#define WIRELESS_11AC 64
#define IW_TXPOW_DBM 0x0000
struct dot11BssType_s { unsigned int net_work_type; };
struct wifi_mib { struct dot11BssType_s dot11BssType; };
struct priv_shared_info { int tgpwr_HT1S_NEW; };
typedef struct rtl8192cd_priv { struct wifi_mib *pmib; struct priv_shared_info *pshare; } RTL_PRIV;
struct net_device { RTL_PRIV *priv; };
struct iw_request_info { unsigned short cmd; };
struct iw_param { int value; unsigned char fixed; unsigned char disabled; unsigned short flags; };
union iwreq_data { char name[IFNAMSIZ]; struct iw_param txpower; };
#define GET_DEV_PRIV(d) ((d)->priv)
int rtl_giwname(struct net_device *dev, struct iw_request_info *info, union iwreq_data *wrqu, char *extra)
{
	RTL_PRIV *priv = GET_DEV_PRIV(dev);
	unsigned int net_type = 0;
	int len;
	(void)info; (void)extra;
	if (priv && priv->pmib)
		net_type = priv->pmib->dot11BssType.net_work_type;
	len = snprintf(wrqu->name, sizeof(wrqu->name), "IEEE 802.11");
	if (net_type & WIRELESS_11A)
		len += snprintf(wrqu->name + len, sizeof(wrqu->name) - len, "a");
	if (net_type & WIRELESS_11B)
		len += snprintf(wrqu->name + len, sizeof(wrqu->name) - len, "b");
	if (net_type & WIRELESS_11G)
		len += snprintf(wrqu->name + len, sizeof(wrqu->name) - len, "g");
	if (net_type & WIRELESS_11N)
		len += snprintf(wrqu->name + len, sizeof(wrqu->name) - len, "n");
	if (net_type & WIRELESS_11AC)
		len += snprintf(wrqu->name + len, sizeof(wrqu->name) - len, "ac");
	return 0;
}
int rtl_giwtxpow(struct net_device *dev, struct iw_request_info *info, union iwreq_data *wrqu, char *extra)
{
	RTL_PRIV *priv = GET_DEV_PRIV(dev);
	int dbm = 17;
	(void)info; (void)extra;
	if (!priv) return -1;
	if (priv->pshare && priv->pshare->tgpwr_HT1S_NEW > 0)
		dbm = priv->pshare->tgpwr_HT1S_NEW / 4;
	wrqu->txpower.value = dbm;
	wrqu->txpower.fixed = 0;
	wrqu->txpower.disabled = 0;
	wrqu->txpower.flags = IW_TXPOW_DBM;
	return 0;
}
int main(void) {
	struct wifi_mib mib = { .dot11BssType = { .net_work_type = 76 } };
	struct priv_shared_info sh = { .tgpwr_HT1S_NEW = 76 };
	RTL_PRIV priv = { .pmib = &mib, .pshare = &sh };
	struct net_device dev = { .priv = &priv };
	union iwreq_data wrqu;
	memset(&wrqu, 0, sizeof(wrqu));
	assert(rtl_giwname(&dev, NULL, &wrqu, NULL) == 0);
	assert(strcmp(wrqu.name, "IEEE 802.11anac") == 0);
	mib.dot11BssType.net_work_type = 11;
	assert(rtl_giwname(&dev, NULL, &wrqu, NULL) == 0);
	assert(strcmp(wrqu.name, "IEEE 802.11bgn") == 0);
	memset(&wrqu, 0, sizeof(wrqu));
	assert(rtl_giwtxpow(&dev, NULL, &wrqu, NULL) == 0 && wrqu.txpower.value == 19 && wrqu.txpower.flags == IW_TXPOW_DBM);
	sh.tgpwr_HT1S_NEW = 0;
	assert(rtl_giwtxpow(&dev, NULL, &wrqu, NULL) == 0 && wrqu.txpower.value == 17);
	dev.priv = NULL;
	assert(rtl_giwname(&dev, NULL, &wrqu, NULL) == 0);
	assert(strcmp(wrqu.name, "IEEE 802.11") == 0);
	assert(rtl_giwtxpow(&dev, NULL, &wrqu, NULL) == -1);
	return 0;
}
"""
  wjs_fixture=(
   "var CBIWifiFrequencyValue = {\n"
   "\tload: function(section_id) {\n"
   "\t\treturn Promise.resolve().then(L.bind(function(data) {\n"
   "\t\t\tvar hwmodelist = L.toArray(data[0] ? data[0].getHWModes() : null)\n"
   "\t\t\t\t.reduce(function(o, v) { o[v] = true; return o }, {});\n\n"
   "\t\t\tthis.modes = [\n"
   "\t\t\t\t'', 'Legacy', true,\n"
   "\t\t\t\t'n', 'N', hwmodelist.n,\n"
   "\t\t\t\t'ac', 'AC', hwmodelist.ac\n"
   "\t\t\t];\n\n"
   "\t\t\tvar htmodelist = L.toArray(data[0] ? data[0].getHTModes() : null)\n"
   "\t\t\t\t.reduce(function(o, v) { o[v] = true; return o }, {});\n"
   "\t\t}, this));\n"
   "\t},\n"
   "\tsetValues: function(bwdt, chan, htval, chval) {\n"
   "\t\tbwdt.value = htval;\n"
   "\t\tchan.value = chval;\n"
   "\t},\n"
   "\twrite: function(section_id, value) {\n"
   "\t\tuci.set('wireless', section_id, 'htmode', value[0] || null);\n"
   "\t\tuci.set('wireless', section_id, 'hwmode', value[1]);\n"
   "\t\tuci.set('wireless', section_id, 'channel', value[2]);\n"
   "\t}\n"
   "};\n"
   "function enc(hwtype, ss, radioNet, crypto_modes) {\n"
   "\t\t\t\tif (hwtype == 'mac80211') {\n"
   "\t\t\t\t\to = ss.taboption('advanced', form.Value, 'beacon_int', _('Beacon Interval'));\n"
   "\t\t\t\t\to.datatype = 'range(15,65535)';\n"
   "\t\t\t\t\to.placeholder = 100;\n"
   "\t\t\t\t\to.rmempty = true;\n"
   "\t\t\t\t}\n"
   "\t\t\t\to = ss.taboption('general', form.ListValue, 'mode', _('Mode'));\n"
   "\t\t\t\to.value('ap', _('Access Point'));\n"
   "\t\t\t\to.value('sta', _('Client'));\n"
   "\t\t\t\to.value('adhoc', _('Ad-Hoc'));\n"
   "\t\t\t\tif (hwtype == 'mac80211') {\n"
   "\t\t\t\t\to = ss.taboption('advanced', form.Flag, 'disassoc_low_ack', _('Disassociate On Low Acknowledgement'), _('Allow AP mode to disconnect STAs based on low ACK condition'));\n"
   "\t\t\t\t\to.default = o.enabled;\n"
   "\t\t\t\t}\n"
   "\t\t\t\tif (0) {}\n"
   "\t\t\t\telse if (hwtype == 'broadcom') {\n"
   "\t\t\t\t\tcrypto_modes.push(['psk2',     'WPA2-PSK',                    33]);\n"
   "\t\t\t\t\tcrypto_modes.push(['psk+psk2', 'WPA-PSK/WPA2-PSK Mixed Mode', 22]);\n"
   "\t\t\t\t\tcrypto_modes.push(['psk',      'WPA-PSK',                     21]);\n"
   "\t\t\t\t}\n"
   "\t\t\t\tcrypto_modes.push(['wep-open',   _('WEP Open System'), 11]);\n"
   "\t\t\t\tcrypto_modes.push(['wep-shared', _('WEP Shared Key'),  10]);\n"
   "\t\t\t\tcrypto_modes.push(['none',       _('No Encryption'),   0]);\n"
   "}\n"
   "function scan_row(rows, q, s, res, radioDev) {\n"
   "\t\t\t\t\trows.push([\n"
   "\t\t\t\t\t\tE('span', { 'style': s }, render_signal_badge(q, res.signal, res.noise)),\n"
   "\t\t\t\t\t\tE('span', { 'style': s }, (res.ssid != null) ? '%h'.format(res.ssid) : E('em', _('hidden'))),\n"
   "\t\t\t\t\t\tE('span', { 'style': s }, '%d'.format(res.channel)),\n"
   "\t\t\t\t\t\tE('span', { 'style': s }, '%h'.format(res.mode)),\n"
   "\t\t\t\t\t\tE('span', { 'style': s }, '%h'.format(res.bssid)),\n"
   "\t\t\t\t\t\tE('span', { 'style': s }, '%h'.format(network.formatWifiEncryption(res.encryption))),\n"
   "\t\t\t\t\t\tE('div', { 'class': 'right' }, E('button', {\n"
   "\t\t\t\t\t\t\t'class': 'cbi-button cbi-button-action important',\n"
   "\t\t\t\t\t\t\t'click': L.bind(this.handleJoin, this, radioDev, res)\n"
   "\t\t\t\t\t\t}, _('Join Network')))\n"
   "\t\t\t\t\t]);\n"
   "}\n"
   "function join_confirm(enc, uci, radioDev, form, bss, wifi_sections, network, nameval) {\n"
   "\tvar section_id = 'wifinet0';\n"
   "\tvar is_psk = (enc && Array.isArray(enc.wpa) && L.toArray(enc.authentication).filter(function(a) { return a == 'psk' })),\n"
   "\t    is_sae = (enc && Array.isArray(enc.wpa) && L.toArray(enc.authentication).filter(function(a) { return a == 'sae' }));\n"
   "\t\t\tvar _d = 0,\n"
   "\t\t\t    replopt = L.toArray(form.lookupOption('replace', '_new_'))[0],\n"
   "\t\t\t    dummyopt = null;\n"
   "\t\t\t\tif (replopt.formvalue('_new_') == '1') {\n"
   "\t\t\t\t\tfor (var i = 0; i < wifi_sections.length; i++)\n"
   "\t\t\t\t\t\tif (wifi_sections[i].device == radioDev.getName())\n"
   "\t\t\t\t\t\t\tuci.remove('wireless', wifi_sections[i]['.name']);\n"
   "\t\t\t\t}\n"
   "\t\t\t\tif (is_sae) {\n"
   "\t\t\t\t\tuci.set('wireless', section_id, 'encryption', 'sae');\n"
   "\t\t\t\t} else if (is_psk) {\n"
   "\t\t\t\t\tuci.set('wireless', section_id, 'encryption', 'psk2');\n"
   "\t\t\t\t}\n"
   "\t\t\t\tuci.set('wireless', section_id, 'mode', (bss.mode == 'Ad-Hoc') ? 'adhoc' : 'sta');\n"
   "\t\t\t\tuci.set('wireless', section_id, 'network', nameval);\n"
   "\t\t\t\treturn network.addNetwork(nameval, { proto: 'dhcp' }).then(function(net) {\n"
   "\t\t\t\t\treturn [is_psk, is_sae, net];\n"
   "\t\t\t\t});\n"
   "}\n"
   "function join_modal(enc, m, s2, zone) {\n"
   "\t\tm.chain('network');\n"
   "\t\tm.chain('firewall');\n"
   "\tvar is_psk = (enc && Array.isArray(enc.wpa) && L.toArray(enc.authentication).filter(function(a) { return a == 'psk' || a == 'sae' })),\n"
   "\t    dummy = 0;\n"
   "\t\t\tzone.default = 'wan';\n"
   "\treturn [is_psk, dummy];\n"
   "}\n"
  )
  w60_fixture="var is_assoc = (net.getBSSID() != '00:00:00:00:00:00' && net.getChannel() && !net.isDisabled()), x = 1;\n"
  rel_fixture=(
   "function f(network, deviceNames, i, s, widgets, _) {\n"
   "\tvar dev = network.getDevice(deviceNames[i]);\n"
   "\tvar o = s.taboption('general', widgets.NetworkSelect, 'network', _('Relay between networks'));\n"
   "\treturn [dev, o];\n"
   "}\n"
  )
  n30_fixture=(
   "function load30(network) {\n"
   "\treturn Promise.all([\n"
   "\t\t\tnetwork.getWANNetworks(),\n"
   "\t\t\tnetwork.getWAN6Networks()\n"
   "\t\t]);\n"
   "}\n"
   "function mac30(dev, _) { var pair = function(a, b) { return [a, b]; }; return pair(_('MAC-Address'), dev.getMAC()); }\n"
   "function render30(data, wan_nets, netstatus, ctstatus, E, _) {\n"
   "\t\treturn E([\n"
   "\t\t\tnetstatus,\n"
   "\t\t\tctstatus\n"
   "\t\t]);\n"
   "}\n"
  )
  netjs_fixture=(
   "function getWifiNetidByNetname(sections, netname) {\n"
   "\tfor (var i = 0; i < sections.length; i++) {\n"
   "\t\tif (typeof(sections[i].network) != 'string')\n"
   "\t\t\tcontinue;\n\n"
   "\t\tvar nets = sections[i].network.split(/\\s+/);\n"
   "\t\tif (nets.indexOf(netname) >= 0) return 'radio0.network' + (i + 1);\n"
   "\t}\n"
   "\treturn null;\n"
   "}\n"
   "function checkEmpty(empty, getWifiNetidBySid, getWifiNetidByNetname) {\n"
   "\tif (empty == true && getWifiNetidBySid(this.sid) != null)\n"
   "\t\tempty = false;\n"
   "\treturn empty;\n"
   "}\n"
  )
  sh_text=(ROOT/'build-rsd0614-initramfs.sh').read_text()
  m=re.search(r'python3 - [^\n]+wireless\.js[^\n]+<<\'PY\'\n(.*?)\nPY\n',sh_text,re.S)
  m2=re.search(r'python3 - [^\n]+60_wifi\.js[^\n]+<<\'PY\'\n(.*?)\nPY\n',sh_text,re.S)
  self.assertIsNotNone(m);self.assertIsNotNone(m2)
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);(root/'giwname.c').write_text(c_src)
   cc=subprocess.run(['gcc','-std=gnu11','-O2','-Wall','-Wextra','-Werror',str(root/'giwname.c'),'-o',str(root/'giwname')],capture_output=True,text=True)
   self.assertEqual(cc.returncode,0,cc.stdout+cc.stderr)
   ex=subprocess.run([str(root/'giwname')],capture_output=True,text=True)
   self.assertEqual(ex.returncode,0,ex.stdout+ex.stderr)
   wjs=root/'wireless.js';wjs.write_text(wjs_fixture)
   w60=root/'60_wifi.js';w60.write_text(w60_fixture)
   rel=root/'relay.js';rel.write_text(rel_fixture)
   n30=root/'30_network.js';n30.write_text(n30_fixture)
   netjs=root/'network.js';netjs.write_text(netjs_fixture)
   patcher=root/'patch_wjs.py';patcher.write_text(m.group(1)+'\n')
   patcher2=root/'patch_60_rel.py';patcher2.write_text(m2.group(1)+'\n')
   for _ in range(2):
    pr=subprocess.run(['python3',str(patcher),str(wjs)],capture_output=True,text=True)
    self.assertEqual(pr.returncode,0,pr.stdout+pr.stderr)
    pr2=subprocess.run(['python3',str(patcher2),str(w60),str(rel),str(n30),str(netjs)],capture_output=True,text=True)
    self.assertEqual(pr2.returncode,0,pr2.stdout+pr2.stderr)
   patched=wjs.read_text()
   for tok in ('htmodelist.VHT80 = true;',"uci.unset('wireless', section_id, 'band');","uci.set('wireless', section_id, 'htmode', value[0] || 'NONE');",".replace(/[+-]$/, '')","'range(0,64)'","var rtl_unsup = null;","crypto_modes.push(['psk2',      'WPA2-PSK',                    35]);","CBIWifiCountryValue, 'country'","'dtim_period'","'isolate'","'maxassoc'","'nat25_disable'","rtl_bssid.depends('mode', 'sta');","unshift('auto', 'auto', true);",".filter(function(a) { return a == 'sae' }).length > 0","if (is_sae && !(is_psk && uci.get('wireless', radioDev.getName(), 'type') == 'rtl8192cd'))","if (hwtype != 'rtl8192cd')","m.chain('dhcp');","uci.set('wireless', radioDev.getName(), 'channel', String(bss.channel));","uci.set('dhcp', nameval, 'ignore', '1');","if (!net) return;","form.Flag, 'reip'"):
    self.assertIn(tok,patched)
   self.assertLess(patched.index("network.addNetwork(nameval, { proto: 'dhcp' }).then(function(net)"),patched.index("uci.set('wireless', section_id, 'network', nameval);"))
   self.assertIn("net.getActiveBSSID() && net.getActiveBSSID() != '00:00:00:00:00:00'",w60.read_text())
   self.assertIn("network.instantiateDevice(deviceNames[i])",rel.read_text())
   self.assertIn("flow_offloading=0",rel.read_text())
   self.assertIn("IPv4 subnet conflict detected:",n30.read_text())
   self.assertIn("dev ? dev.getMAC() : '-'",n30.read_text())
   self.assertIn("getWifiNetidByNetname(this.sid) != null",netjs.read_text())
   self.assertIn("var nets = L.toArray(sections[i].network);",netjs.read_text())
   if shutil.which('node'):
    for jf in (wjs,w60,rel,n30,netjs):
     nc=subprocess.run(['node','--check',str(jf)],capture_output=True,text=True)
     self.assertEqual(nc.returncode,0,nc.stderr)
    # Verify WPA2-PSK is NOT misclassified as SAE, WPA2/WPA3-Transition falls back to psk2,
    # Join auto-replaces prior STA, syncs channel, sets dhcp.ignore=1, optional reip,
    # wireless.network is set AFTER addNetwork resolves (coupled with network.js isEmpty fix),
    # AND 30_network.js detects subnet overlap & tolerates null dev.getMAC()!
    node_test=(
     patched + "\n" + n30.read_text() + "\n" + netjs.read_text() + "\n"
     "String.prototype.format=function(){let i=0,a=arguments;return this.replace(/%s/g,()=>String(a[i++]));};\n"
     "const L={toArray:a=>Array.isArray(a)?a:(a==null?[]:[a]),isObject:o=>o!=null&&typeof o=='object'};\n"
     "let lastEnc=null,sets=[],rems=[],adds=[];\n"
     "const mkUci=(t,lanIp)=>({get:(c,s,o)=>c=='wireless'&&o=='type'?t:(c=='network'&&s=='lan'&&o=='ipaddr'?(lanIp||'192.168.1.1'):null),set:(c,s,o,v)=>{sets.push([c,s,o,v]);if(o=='encryption')lastEnc=v;},add:(c,ty,n)=>{adds.push([c,ty,n]);},remove:(c,s)=>{rems.push([c,s]);},unset:()=>{}});\n"
     "const mkForm=(repl,reip)=>({lookupOption:k=>k=='replace'?[{formvalue:()=>repl}]:(k=='reip'?[{formvalue:()=>reip}]:[])});\n"
     "let sawNetBeforeAdd=false;\n"
     "const netMock={addNetwork:n=>{if(sets.some(s=>s[0]=='wireless'&&s[2]=='network'))sawNetBeforeAdd=true;return {then:fn=>fn(n)};}};\n"
     "const rdev={getName:()=>'radio0'};\n"
     "const bwdt={},chan={}; CBIWifiFrequencyValue.setValues(bwdt,chan,'HT40+','6');\n"
     "if(bwdt.value!=='HT40'||chan.value!=='6')process.exit(6);\n"
     "const existing=[{'.name':'ap0',device:'radio0',mode:'ap'},{'.name':'oldsta',device:'radio0',mode:'sta'}];\n"
     "const c1=join_confirm({wpa:[2],authentication:['psk']},mkUci('rtl8192cd'),rdev,mkForm('0','1'),{channel:149},existing,netMock,'wwan');\n"
     "if(sawNetBeforeAdd||!sets.some(s=>s[0]=='wireless'&&s[2]=='network'&&s[3]=='wwan'))process.exit(18);\n"
     "if(c1[0]!==true||c1[1]!==false||lastEnc!=='psk2')process.exit(1);\n"
     "if(!rems.some(r=>r[1]=='oldsta')||rems.some(r=>r[1]=='ap0'))process.exit(11);\n"
     "if(!sets.some(s=>s[0]=='wireless'&&s[1]=='radio0'&&s[2]=='channel'&&s[3]=='149'))process.exit(12);\n"
     "if(!sets.some(s=>s[0]=='network'&&s[1]=='lan'&&s[2]=='auto_renumber_on_conflict'&&s[3]=='1')||sets.some(s=>s[0]=='network'&&s[2]=='ipaddr'))process.exit(13);\n"
     "if(!sets.some(s=>s[0]=='dhcp'&&s[1]=='wwan'&&s[2]=='ignore'&&s[3]=='1'))process.exit(14);\n"
     "lastEnc=null;\n"
     "const c2=join_confirm({wpa:[2],authentication:['psk','sae']},mkUci('rtl8192cd'),rdev,mkForm('0','0'),{channel:36},[],netMock,'wwan');\n"
     "if(c2[0]!==true||c2[1]!==true||lastEnc!=='psk2')process.exit(2);\n"
     "lastEnc=null;\n"
     "const c3=join_confirm({wpa:[3],authentication:['sae']},mkUci('rtl8192cd'),rdev,mkForm('0','0'),{channel:36},[],netMock,'wwan');\n"
     "if(c3[0]!==false||c3[1]!==true||lastEnc!=='sae')process.exit(3);\n"
     "lastEnc=null;\n"
     "const c4=join_confirm({wpa:[2],authentication:['psk','sae']},mkUci('mac80211'),rdev,mkForm('0','0'),{channel:36},[],netMock,'wwan');\n"
     "if(lastEnc!=='sae')process.exit(4);\n"
     "const m_chains=[]; const s2opts=[];\n"
     "const uci=mkUci('rtl8192cd','192.168.1.1'); const form={Flag:'FLAG'}; const _=x=>x;\n"
     "const m=join_modal({wpa:[2],authentication:['psk']},{chain:c=>m_chains.push(c)},{option:(t,n)=>{const o={t,n};s2opts.push(o);return o;}},{});\n"
     "const o=join_modal({wpa:[],authentication:[]},{chain:()=>{}},{option:()=>({})},{});\n"
     "if(m[0]!==true||o[0]!==false||!m_chains.includes('dhcp')||!s2opts.some(x=>x.n=='reip'))process.exit(5);\n"
     "if(mac30(null,_)[1]!=='-'||mac30({getMAC:()=>'aa:bb'},_)[1]!=='aa:bb')process.exit(19);\n"
     "if(getWifiNetidByNetname([{network:['wwan','guest']}],'wwan')!=='radio0.network1')process.exit(20);\n"
     "if(checkEmpty.call({sid:'wwan'},true,()=>null,n=>n=='wwan'?'radio0.network1':null)!==false)process.exit(21);\n"
     "const E=(tag,a,c)=>Array.isArray(tag)?tag:{tag,a,c};\n"
     "const rBad=render30([0,0,0,0,{getIPAddrs:()=>['192.168.1.1/24']}],[{getName:()=>'wwan',getIPAddrs:()=>['192.168.1.30/24']}],'ns','ct',E,_);\n"
     "if(rBad.length!==3||rBad[0].a.class!=='alert-message warning')process.exit(15);\n"
     "const rOk=render30([0,0,0,0,{getIPAddrs:()=>['192.168.8.1/24']}],[{getName:()=>'wwan',getIPAddrs:()=>['192.168.1.30/24']}],'ns','ct',E,_);\n"
     "if(rOk.length!==2)process.exit(16);\n"
     "const rLanSelf=render30([0,0,0,0,{getIPAddrs:()=>['192.168.1.1/24']}],[{getName:()=>'lan',getIPAddrs:()=>['192.168.1.1/24']}],'ns','ct',E,_);\n"
     "if(rLanSelf.length!==2)process.exit(17);\n"
    )
    ev=subprocess.run(['node','-e',node_test],capture_output=True,text=True)
    self.assertEqual(ev.returncode,0,ev.stderr)
 def test_vg_rgmii_pcie_patch_applies_and_validates(self):
  pci_fixture=(
   '/* pci-realtek fixture */\n'
   'static int realtek_pci_raw_read(void __iomem *mem, int where, int size, uint32_t *value)\n'
   '{\n\t(void)mem; (void)where; (void)size; *value = 0x12345678u; return PCIBIOS_SUCCESSFUL;\n}\n\n'
   'static int realtek_pci_read(struct pci_bus *bus, unsigned int devfn, int where, int size, uint32_t *value)\n'
   '{\n'
   '\tstruct realtek_pci_controller *rpc = bus->sysdata;\n'
   '\tif (0) {\n'
   '\t}\n'
   '\telse\n'
   '\tif(bus->number == rpc->bus_number+1) {\n'
   '\t\t/* PCIE devices directly connected */\n'
   '\t\tif (PCI_SLOT(devfn) == 0){\n'
   '\t\t\tif(value)\n'
   '\t\t\t\trealtek_pci_raw_read(rpc->dev_cfg0_base + (PCI_FUNC(devfn) << 12), where, size, value);\n'
   '\t\t}\n'
   '\t\telse return PCIBIOS_DEVICE_NOT_FOUND;\n'
   '\t}\n'
   '\telse {\n'
   '\t\tif (PCI_SLOT(devfn) == 0) {\n'
   '\t\t\t__raw_writel(((bus->number) << 8) | (PCI_SLOT(devfn) << 3) | PCI_FUNC(devfn), rpc->rc_ext_base+0x0c);\n'
   '\t\t\tif(value)\n'
   '\t\t\t\trealtek_pci_raw_read(rpc->dev_cfg1_base, where, size, value);\n'
   '\t\t}\t\n'
   '\t}\n'
   '\n'
   '\treturn PCIBIOS_SUCCESSFUL;\n'
   '}\n\n'
   '#ifdef SIM_IRAM\n'
   '__attribute__ ((section(".iram")))\n'
   '#endif\n'
   'int realtek_pci_raw_write(void __iomem *mem, int where, int size, uint32_t value){\n'
   '\tu32 data;\n'
   '\tint s,v;\n'
   '\n'
   '\tswitch (size) {\n'
   '\t\tcase 1:\n'
   '\t\tcase 2:\n'
   '\t\t\tdata = __raw_readl(mem + (where & ~3));\n'
   '\t\t\ts = ((where & 3) * 8);\n'
   '\t\t\tv = ~(size==1?0xff:0xffff) << s;\n'
   '\t\t\tdata = (data & v) | (value << s);\n'
   '\t\t\tbreak;\n'
   '\t\tcase 4:\n'
   '\t\t\tdata = value;\n'
   '\t\t\tbreak;\n'
   '\t\tdefault:\n'
   '\t\t\treturn PCIBIOS_BAD_REGISTER_NUMBER;\n'
   '\t}\n'
   '\t__raw_writel(data, mem + (where & ~3));\n'
   '\treturn PCIBIOS_SUCCESSFUL;\n'
   '}\n\n'
   'static int realtek_pci_write(struct pci_bus *bus, unsigned int devfn, int where, int size, uint32_t value)\n'
   '{\n'
   '\tstruct realtek_pci_controller *rpc = bus->sysdata;\n'
   '\tif (0) {\n'
   '\t}\n'
   '\telse\n'
   '\tif(bus->number == rpc->bus_number+1) {\n'
   '\t\t/* PCIE devices directly connected */\n'
   '\t\tif (PCI_SLOT(devfn) == 0){\n'
   '\t\t\trealtek_pci_raw_write(rpc->dev_cfg0_base + (PCI_FUNC(devfn) << 12), where, size, value);\n'
   '\t\t}\n'
   '\t\telse return PCIBIOS_DEVICE_NOT_FOUND;\n'
   '\t}\n'
   '\telse {\n'
   '\t\tif (PCI_SLOT(devfn) == 0) {\n'
   '\t\t\t// (0xc = PCIE0 IPCFG)\n'
   '\t\t\t__raw_writel(((bus->number) << 8) | (PCI_SLOT(devfn) << 3) | PCI_FUNC(devfn), rpc->rc_ext_base+0x0c);\n'
   '\t\t\trealtek_pci_raw_write(rpc->dev_cfg1_base, where, size, value);\n'
   '\t\t}\t\n'
   '\t}\n'
   '\n'
   '\treturn PCIBIOS_SUCCESSFUL;\n'
   '}\n\n'
   'static int realtek_pcie_check_link(struct realtek_pci_controller *rpc)\n'
   '{\n'
   '\tint i = 20;\n'
   '\tu32 val = 0;\n'
   '\n'
   '\tdo\n'
   '\t{\n'
   '\t\tval = __raw_readl(rpc->rc_cfg_base + 0x728);\n'
   '\t\tif((val & 0x1f) == 0x11)\n'
   '\t\t\treturn 1;\n'
   '\n'
   '\t\tmdelay(100);\n'
   '\t} while (i--);\n'
   '\n'
   '\treturn 0;\n'
   '}\n'
   '\n'
   'static inline void realtek_pcie_device_reset(struct realtek_pci_controller *rpc)\n'
   '{\n'
   '\tu32 val;\n'
   '\n'
   '\t/*\n'
   '\t * Vendor "device reset": pulse SR PCIE_PHY0 (0xb8000050) bit1 - assert,\n'
   '\t * hold ~300 ms, deassert. The old CLKMANAGE bit26 toggle here was a\n'
   '\t * no-op for the PHY and never brought the RTL8822BE endpoint out of\n'
   '\t * reset (LTSSM stuck at 0x02). This is the vendor stock-kernel behaviour.\n'
   '\t */\n'
   '\tval = sr_r32(REALTEK_SR_PCIE_PHY0);\n'
   '\tsr_w32(val & ~BIT(1), REALTEK_SR_PCIE_PHY0);\n'
   '\tmdelay(300);\n'
   '\tval = sr_r32(REALTEK_SR_PCIE_PHY0);\n'
   '\tsr_w32(val | BIT(1), REALTEK_SR_PCIE_PHY0);\n'
   '}\n'
   '\n'
   'static inline void realtek_pcie_mdio_reset(struct realtek_pci_controller *rpc)\n'
   '{\n'
   '\t/*\n'
   '\t * Release the PCIe PHY digital reset. THE key fix: the stock D-Link\n'
   '\t * kernel writes 8/9/0xb to SR+0x100 (0xb8000100) - the only code in the\n'
   '\t * whole vendor kernel that touches that register - NOT PCIE_PHY0 (0x50)\n'
   '\t * as the old mainline code did. Without it the endpoint PHY stays held\n'
   '\t * in reset and the link never leaves LTSSM polling.\n'
   '\t */\n'
   '\tsr_w32(0x8, REALTEK_SR_MDIORST);\n'
   '\tsr_w32(0x9, REALTEK_SR_MDIORST);\n'
   '\tsr_w32(0xb, REALTEK_SR_MDIORST);\n'
   '}\n'
   '\n'
   'static inline void realtek_pcie_phy_reset(struct realtek_pci_controller *rpc)\n'
   '{\n'
   '\t//(0x8 = PCIE0 PWRCR)\n'
   '\t__raw_writel(0x01, rpc->rc_ext_base+0x8);\t//bit7:PHY reset=0   bit0: Enable LTSSM=1\n'
   '\t__raw_writel(0x81, rpc->rc_ext_base+0x8);\t//bit7:PHY reset=1   bit0: Enable LTSSM=1\n'
   '}\n'
   '\n'
   '/*\n'
   " * PCIe RC bring-up mirroring the stock D-Link kernel's pcie_init (reverse-\n"
   ' * engineered from the vendor vmlinux). This trains the RTL8822BE link on the\n'
   ' * DIR-842 (RTL8197F) where the previous hackpascal/SDK-derived sequence did\n'
   ' * not - verified on hardware via a live insmod harness before baking in here.\n'
   ' * Crystal (40 vs 25 MHz) is read from the bootstrap register, not the DTS clk.\n'
   ' */\n'
   'static void realtek_pcie_reset(struct realtek_pci_controller *rpc)\n'
   '{\n'
   '\tu32 val;\n'
   '\tint is40 = !!(sr_r32(REALTEK_SR_REG_BOOTSTRAP) & REALTEK_SR_BS_40MHZ);\n'
   '\n'
   '\t/* clock enable: vendor sets only bits 12,13,18 then 14 (NOT 19,20,26) */\n'
   '\tval = sr_r32(REALTEK_SR_CLKMANAGE);\n'
   '\tval |= BIT(12)|BIT(13)|BIT(18);\n'
   '\tsr_w32(val, REALTEK_SR_CLKMANAGE);\n'
   '\tval = sr_r32(REALTEK_SR_CLKMANAGE);\n'
   '\tval |= BIT(14);\n'
   '\tsr_w32(val, REALTEK_SR_CLKMANAGE);\n'
   '\tmdelay(10);\n'
   '\n'
   '\t/* PHY digital-reset release (SR+0x100) - the mainline-missing step */\n'
   '\trealtek_pcie_mdio_reset(rpc);\n'
   '\tmdelay(10);\n'
   '\n'
   '\trealtek_pcie_phy_reset(rpc);\t/* PWRCR pulse #1 */\n'
   '\tmdelay(10);\n'
   '\n'
   '\t/* crystal-tuning MDIO (vendor values; short table, not the old 20-write one) */\n'
   '\tif (is40) {\n'
   '\t\trealtek_pcie_mdio_write(rpc, 0x0f, 0x12f6);\n'
   '\t\trealtek_pcie_mdio_write(rpc, 0x00, 0x0071);\n'
   '\t\trealtek_pcie_mdio_write(rpc, 0x06, 0x1ac1);\n'
   '\t} else {\n'
   '\t\trealtek_pcie_mdio_write(rpc, 0x00, 0x0071);\n'
   '\t\trealtek_pcie_mdio_write(rpc, 0x06, 0x18c1);\n'
   '\t}\n'
   '\tmdelay(10);\n'
   '\n'
   '\trealtek_pcie_phy_reset(rpc);\t/* PWRCR pulse #2 */\n'
   '\n'
   '\trealtek_pcie_device_reset(rpc);\t/* SR PCIE_PHY0 bit1 clear/300ms/set */\n'
   '\tmdelay(10);\n'
   '}\n'
   '\n'
   'static void load_ranges(struct pci_controller *hose, struct device_node *node)\n'
   '{\n'
   '\t(void)hose; (void)node;\n'
   '}\n'
   '\n'
   'static int realtek_pci_probe_link(struct platform_device *pdev, struct realtek_pci_controller *rpc, int id)\n'
   '{\n'
   '\tu32 val;\n'
   '\tu16 cmd;\n'
   '\tu8 v8;\n'
   '\tif (IS_ERR(rpc->dev_cfg1_base))\n'
   '\t\treturn PTR_ERR(rpc->dev_cfg1_base);\n'
   '\n'
   '\trpc->clk = devm_clk_get(&pdev->dev, NULL);\n'
   '\tif(!rpc->clk)\n'
   '\t\treturn PTR_ERR(rpc->clk);\n'
   '\n'
   '\tiomem_resource.start = 0;\n'
   '\trpc->pci_controller.mem_resource = &rpc->mem_res;\n'
   '\tload_ranges(&rpc->pci_controller, pdev->dev.of_node);\n'
   '\n'
   '\trealtek_pcie_reset(rpc);\n'
   '\n'
   '\trpc->link_up = realtek_pcie_check_link(rpc);\n'
   '\t/*\n'
   '\t * Diagnostic: dump the raw LTSSM/link register (rc_cfg + 0x728; low 5\n'
   '\t * bits == 0x11 means L0 = trained) and the ref clock the PHY was tuned\n'
   '\t * for. If the link is still down after the 25 MHz clock fix, this line\n'
   "\t * shows WHICH state it's stuck in (0x0d detect / 0x1x config...) and\n"
   '\t * confirms clk=25000000, without needing devmem in userspace.\n'
   '\t */\n'
   '\tdev_info(&pdev->dev, "PCIe RC%d link check: LTSSM(0x728)=0x%08x clk=%luHz link_up=%d\\n",\n'
   '\t\t id, __raw_readl(rpc->rc_cfg_base + 0x728),\n'
   '\t\t clk_get_rate(rpc->clk), rpc->link_up);\n'
   '\tif (!rpc->link_up) {\n'
   '\t\t/*\n'
   '\t\t * Link never reached L0 (LTSSM != 0x11). Do NOT fall through to\n'
   '\t\t * the dev_cfg0_base config read below: a config-space access to a\n'
   "\t\t * downstream device that isn't there gets no PCIe completion and\n"
   '\t\t * HARD-HANGS the CPU bus (no exception, no timeout, no recovery -\n'
   '\t\t * observed on DIR-842 as a dead lock right after this warn). Bail\n'
   '\t\t * cleanly instead so the kernel keeps booting AND the other root\n'
   '\t\t * complex (pcie1@18b20000) still gets a chance to probe - the\n'
   '\t\t * RTL8822BE may actually sit on that one.\n'
   '\t\t */\n'
   '\t\tdev_warn(&pdev->dev, "PCIe link is down - skipping bus (no device)\\n");\n'
   '\t\treturn 0;\n'
   '\t}\n'
   '\n'
   '\tcmd = PCI_COMMAND_MASTER | PCI_COMMAND_IO | PCI_COMMAND_MEMORY;\n'
   '\t__raw_writew(cmd, rpc->rc_cfg_base + PCI_COMMAND);\n'
   '\n'
   '\t// Set MAX_PAYLOAD_SIZE to 128B,default\n'
   '\tv8 = __raw_readb(rpc->dev_cfg0_base + 0x78);\n'
   '\tv8 &= ~(PCI_EXP_DEVCTL_PAYLOAD);\n'
   '\t__raw_writeb(v8, rpc->rc_cfg_base + 0x78);\n'
   '\n'
   '\treturn 1;\n'
   '}\n'
  )
  irq_fixture=(
   'static void realtek_irq_dispatch(void)\n'
   '{\n'
   '\tu32 pending;\n'
   '\tpending = ic_r32(REALTEK_IC_REG_MASK) &\n'
   '\t\t\t  ic_r32(REALTEK_IC_REG_STATUS);\n'
   '\n'
   '\tif (pending & mips_chip_irqs) {\n'
   '\t\t/*\n'
   '\t\t * interrupts routed to mips core found here\n'
   "\t\t * clear these bits as they can't be handled here\n"
   '\t\t */\n'
   '\t\tic_w32(mips_chip_irqs, REALTEK_IC_REG_STATUS);\n'
   '\t\tpending &= ~mips_chip_irqs;\n'
   '\n'
   '\t\tif (!pending)\n'
   '\t\t        return;\n'
   '\t}\n'
   '\n'
   '\tif (!pending) {\n'
   '\t\tspurious_interrupt();\n'
   '\t}\n'
   '}\n'
  )
  sheipa_fixture=(
   '#include <linux/err.h>\n'
   '#include <linux/platform_device.h>\n'
   '#include <linux/scatterlist.h>\n'
   '#include <asm/mipsregs.h>\t/* read_c0_count() \u2014 IRQ-off-safe wall-clock bound */\n'
   '\n'
   '/* SPIC FLASH Headder */\n'
   '#include "spi-sheipa.h"\n\n'
   'static u32 f_getdr(void) {\n'
   '\tif (dr_num > 31)\n'
   '\t\treturn DW_ECHRNG;\n'
   '\n'
   '\t/* Wait for RX FIFO non-empty (RFNE) before popping the data register.\n'
   '\t * The hardware dr[] read BLOCKS the CPU until a word is present. Under\n'
   '\t * sustained command read/write switching \u2014 jffs2 overlay writes\n'
   '\t */\n'
   '\t\t\tif ((read_c0_count() - t0) > 10000000u) {\n'
   '\t\t\t\tpr_err_ratelimited("spi-sheipa: getdr RFNE timeout \u2014 controller wedged, aborting read\\n");\n'
   '\t\t\t\tspi_flash_map->ssienr = 0;\n'
   '\t\t\t\treturn 0;\n'
   '\t\t\t}\n'
   '\t\t\tcpu_relax();\n'
   '}\n'
   'static void f_wait_busy(void) {\n'
   '\n'
   '\tspi_flash_map = dev->regs;\n'
   '\n'
   '\twhile (timeout--) {\n'
   '\t\tif (DW_BIT_GET_UNSHIFTED\n'
   '\t\t    (spi_flash_map->sr, bfoSPI_FLASH_SR_TXE)) {\n'
   '\t\t\tpr_info("spi_flash: transfer error.\\n");\n'
   '\t\t\treturn;\n'
   '\t\t}\n'
   '\n'
   '\t\tcpu_relax();\n'
   '\t}\n'
   '\tpr_err("spi-sheipa: spi_flash_wait_busy TIMEOUT (controller wedged)\\n");\n'
   '}\n'
   '\n'
   '/*\n'
   ' */\n'
   'static void f_wr(void) {\n'
   '\t}\n'
   '\tcnt = len % 4;\n'
   '\tif (cnt > 0) {\n'
   '\t\tmemcpy(&data, buf, cnt);\n'
   '\t\tbuf += cnt;\n'
   '\t\t*addr = data;\n'
   '}\n'
   'static void f_rd(void) {\n'
   '\tcnt = len % 4;\n'
   '\tif (cnt > 0) {\n'
   '\t\tdata = *addr;\n'
   '\t\tmemcpy(buf, &data, 4);\n'
   '\t\taddr++;\n'
   '\t\tbuf += cnt;\n'
   '\t}\n'
   '}\n'
   'static void f_cmd(void) {\n'
   '\tuint32_t type;\n'
   '\tuint8_t cmd;\n'
   '\n'
   '\tcmd = buf[0];\n'
   '\tif (!enable_addr_4byte_mode) {\n'
   '\t\taddr = (uint32_t) ((buf[1] << 16) | (buf[2] << 8) | (buf[3]));\n'
   '\t} else {\n'
   '\t\taddr = (uint32_t) ((buf[1] << 24) | (buf[2] << 16) |\n'
   '\t\t\t\t   (buf[3] << 8) | (buf[4]));\n'
   '\t}\n'
   '\n'
   '\tflash_mode = buf[5];\n'
   '\tdummy = buf[6];\n'
   '\ttype = buf[7];\n'
   '\taddr_offset = addr;\n'
   '\tfirst_cmd_xfer = cmd;\n'
   '\tfirst_dummy_xfer = dummy;\n'
   '}\n'
   'static void f_loop(void) {\n'
   '\t\tspi_bc_op(2, \'C\');\t/* command-mode FIFO read */\n'
   '\t\tif (len <= FIFO_SIZE) {\n'
   '\t\t\tenable_cs_read(dws, len);\n'
   '\t\t\tcnt = len / 4;\n'
   '\t\t\tfor (i = 0; i < cnt; i++) {\n'
   '\t\t\t\tdata = spi_flash_getdr(dws, 0, DATA_WORD);\n'
   '\t\t\t\tmemcpy(buf, &data, 4);\n'
   '\t\t\t\tbuf += 4;\n'
   '\t\t\t}\n'
   '\t\t\tcnt = len % 4;\n'
   '\t\t\tif (cnt > 0) {\n'
   '\t\t\t\tdata = spi_flash_getdr(dws, 0, DATA_WORD);\n'
   '\t\t\t\tmemcpy(buf, &data, cnt);\n'
   '\t\t\t\tbuf += cnt;\n'
   '\t\t\t}\n'
   '\t\t} else {\n'
   '\t\t\tenable_cs_read(dws, FIFO_SIZE);\n'
   '\t\t\tcnt = FIFO_SIZE / 4;\n'
   '\t\t\tfor (i = 0; i < cnt; i++) {\n'
   '\t\t\t\tdata = spi_flash_getdr(dws, 0, DATA_WORD);\n'
   '\t\t\t\tmemcpy(buf, &data, 4);\n'
   '\t\t\t\tbuf += 4;\n'
   '\t\t\t}\n'
   '\t\t\t */\n'
   '\t\t\tt = (len - FIFO_SIZE) / FIFO_SIZE;\n'
   '\t\t\taddr = addr + FIFO_SIZE;\n'
   '\t\t\twhile (t > 0) {\n'
   '\t\t\t\tselect_op(dws, addr, dummy, flash_mode, type,\n'
   '\t\t\t\t\t  cmd);\n'
   '\t\t\t\tenable_cs_read(dws, FIFO_SIZE);\n'
   '\t\t\t\tfor (i = 0; i < cnt; i++) {\n'
   '\t\t\t\t\tdata =\n'
   '\t\t\t\t\t    spi_flash_getdr(dws, 0,\n'
   '\t\t\t\t\t\t\t    DATA_WORD);\n'
   '\t\t\t\t\tmemcpy(buf, &data, 4);\n'
   '\t\t\t\t\tbuf += 4;\n'
   '\t\t\t\t}\n'
   '\t\t\t\taddr = addr + FIFO_SIZE;\n'
   '\t\t\t\tt--;\n'
   '\t\t\t}\n'
   '\t\t\ttmp = len % FIFO_SIZE;\n'
   '\t\t\tif (tmp > 0) {\n'
   '\t\t\t\tselect_op(dws, addr, dummy, flash_mode, type,\n'
   '\t\t\t\t\t  cmd);\n'
   '\t\t\t\tenable_cs_read(dws, tmp);\n'
   '\t\t\t\tcnt = tmp / 4;\n'
   '\t\t\t\tfor (i = 0; i < cnt; i++) {\n'
   '\t\t\t\t\tdata =\n'
   '\t\t\t\t\t    spi_flash_getdr(dws, 0,\n'
   '\t\t\t\t\t\t\t    DATA_WORD);\n'
   '\t\t\t\t\tmemcpy(buf, &data, 4);\n'
   '\t\t\t\t\tbuf += 4;\n'
   '\t\t\t\t}\n'
   '\t\t\t\tcnt = tmp % 4;\n'
   '\t\t\t\tif (cnt > 0) {\n'
   '\t\t\t\t\tdata =\n'
   '\t\t\t\t\t    spi_flash_getdr(dws, 0,\n'
   '\t\t\t\t\t\t\t    DATA_WORD);\n'
   '\t\t\t\t\tmemcpy(buf, &data, cnt);\n'
   '\t\t\t\t\tbuf += cnt;\n'
   '\t\t\t\t}\n'
   '\t\t\t}\n'
   '\t\t}\n'
   '}\n'
   'static int f_xfer(void) {\n'
   '\tSPI_STATISTICS_INCREMENT_FIELD(statm, messages);\n'
   '\tSPI_STATISTICS_INCREMENT_FIELD(stats, messages);\n'
   '\n'
   '\tspin_lock_irqsave(&master->bus_lock_spinlock, flags);\n'
   '\n'
   '\tlist_for_each_entry(t, &msg->transfers, transfer_list) {\n'
   '\n'
   '\t\t\tif (spi->max_speed_hz > dws->max_freq) {\n'
   '\t\t\t\tdev_err(&spi->dev, "unsupported freq %dHz\\n",\n'
   '\t\t\t\t\tspi->max_speed_hz);\n'
   '\t\t\t\t/* must not return with bus_lock_spinlock held +\n'
   '\t\t\t\t * IRQs off, or every later flash access deadlocks */\n'
   '\t\t\t\tspin_unlock_irqrestore(&master->bus_lock_spinlock, flags);\n'
   '\t\t\t\treturn -EIO;\n'
   '\t\t\t}\n'
   '\t\t\tclk_div =\n'
   '\t\t\telse\n'
   '\t\t\t\tdo_spi_send(dws, t->tx_buf, t->len);\n'
   '\t\t}\n'
   '\t\tif (t->rx_buf)\n'
   '\t\t\tdo_spi_recv(dws, t->rx_buf, t->len);\n'
   '\n'
   '\t\tmsg->actual_length += t->len;\n'
   '\t}\n'
   '\t((struct spi_flash_portmap *)dws->regs)->ssienr = 0;\n'
   '\tudelay(2);\n'
   '\n'
   '\tspin_unlock_irqrestore(&master->bus_lock_spinlock, flags);\n'
   '\tspi_res_release(master, msg);\n'
   '\tmsg->status = 0;\n'
   '\tspi_finalize_current_message(master);\n'
   '\n'
   '\treturn 0;\n'
   '}\n'
   '\n'
   'static int dw_spi_setup(struct spi_device *spi)\n'
   '{\n'
   '\n'
   '\t/* for auto mode */\n'
   '\tauto_mem = platform_get_resource(pdev, IORESOURCE_MEM, 1);\n'
   '\tif (mem == NULL) {\n'
   '\t\tstatus = -ENODEV;\n'
   '\t\tgoto err_unmap;\n'
   '\t}\n'
   '\n'
   '\tspi->auto_regs = devm_ioremap_resource(&pdev->dev, auto_mem);\n'
   '\tmaster->max_speed_hz = spi->max_freq;\n'
   '\n'
   '\tplatform_set_drvdata(pdev, spi);\n'
   '\tdev_set_drvdata(&pdev->dev, master);\n'
   '\n'
   '\tstatus = devm_spi_register_master(&pdev->dev, master);\n'
   '\tif (status < 0)\n'
   '\treturn 0;\n'
   '\n'
   'err_clk:\n'
   '\tif (!IS_ERR(clk))\n'
   '\t\tclk_disable_unprepare(clk);\n'
   '\tiounmap(spi->auto_regs);\n'
   'err_unmap:\n'
   '\tiounmap(spi->regs);\n'
   'err_put_master:\n'
   '\tspi_master_put(master);\n'
   '\n'
   '}\n'
   '\n'
   'static int sheipa_spi_remove(struct platform_device *pdev)\n'
   '{\n'
   '\tstruct sheipa_spi *spi;\n'
   '\tstruct resource *mem;\n'
   '\n'
   '\tspi = platform_get_drvdata(pdev);\n'
   '\tplatform_set_drvdata(pdev, NULL);\n'
   '\n'
   '\tiounmap(spi->regs);\n'
   '\tspi_unregister_master(spi->master);\n'
   '\tmem = platform_get_resource(pdev, IORESOURCE_MEM, 0);\n'
   '\trelease_mem_region(mem->start, resource_size(mem));\n'
   '\n'
   '\treturn 0;\n'
   '}\n\n'
  )
  regs_fixture=(
   '#ifndef _RTL819X_REGS_H\n#define _RTL819X_REGS_H\n'
   '#define RTL819X_SYSTEM_BASE 0xB8000000\n#define RTL819X_SWCORE_BASE 0xBB800000\n'
   '#define CPU_IFACE_BASE (RTL819X_SYSTEM_BASE + 0x10000)\n'
   '#define CPUICR (0x000 + CPU_IFACE_BASE)\n'
   '#define CPURPDCR0 (0x004 + CPU_IFACE_BASE)\n#define CPURPDCR1 (0x008 + CPU_IFACE_BASE)\n'
   '#define CPURPDCR2 (0x00c + CPU_IFACE_BASE)\n#define CPURPDCR3 (0x010 + CPU_IFACE_BASE)\n'
   '#define CPURPDCR4 (0x014 + CPU_IFACE_BASE)\n#define CPURPDCR5 (0x018 + CPU_IFACE_BASE)\n'
   '#define CPURMDCR0 (0x01c + CPU_IFACE_BASE)\n#define CPUTPDCR0 (0x020 + CPU_IFACE_BASE)\n'
   '#define CPUTPDCR1\t\t\t(0x024 + CPU_IFACE_BASE)\t/* Tx pkthdr desc ctrl 1 */\n'
   '#define CPUIIMR\t\t\t\t(0x028 + CPU_IFACE_BASE)\t/* interrupt mask */\n'
   '#define CPUIISR\t\t\t\t(0x02c + CPU_IFACE_BASE)\t/* interrupt status */\n'
   '#define DMA_CR0\t\t\t\t(0x03c + CPU_IFACE_BASE)\n'
   '#define DMA_CR1\t\t\t\t(0x040 + CPU_IFACE_BASE)\n'
   '#define DMA_CR2\t\t\t\t(0x044 + CPU_IFACE_BASE)\n'
   '#define TXRINGCR (0x078 + CPU_IFACE_BASE)\n#define DMA_CR4 (0x0a0 + CPU_IFACE_BASE)\n#define CPUICR1 (0x0a4 + CPU_IFACE_BASE)\n'
   '#define TXCMD (1 << 31)\n#define RXCMD (1 << 30)\n#define BUSBURST_128WORDS (2 << 28)\n#define MBUF_2048BYTES (4 << 24)\n#define TXFD (1 << 23)\n'
   '#define PKTHDR_DESC_RUNOUT_IE_ALL (0x3f << 17)\n#define MBUF_DESC_RUNOUT_IE_ALL (1 << 16)\n'
   '#define PKTHDR_DESC_RUNOUT_IP_ALL (0x3f << 17)\n#define MBUF_DESC_RUNOUT_IP_ALL (1 << 16)\n'
   '#define RX_DONE_IE_ALL (0x3f << 3)\n#define TX_ALL_DONE_IE_ALL ((1<<1)|(1<<2)|(1<<12)|(1<<13))\n'
   '#define TX_ALL_DONE_IP_ALL\t\t(TX_ALL_DONE_IP0 | TX_ALL_DONE_IP1 | \\\n'
   '\t\t\t\t\t TX_ALL_DONE_IP2 | TX_ALL_DONE_IP3)\n\n'
   '/* ---- DMA_CR0 / DMA_CR4 / CPUICR1 ---------------------------------------- */\n'
   '#define LowFifoMark_OFFSET\t\t8\n'
   '#define LowFifoMark_MASK\t\t(0xff << 8)\n'
   '#define HiFifoMark_MASK\t\t\t(0xff << 0)\n'
   '#define TX_RING0_TAIL_AWARE\t\t(1 << 0)\n'
   '#define CF_PKT_HDR_TYPE_OFFSET\t\t8\n'
   '#define CF_PKT_HDR_TYPE_MASK\t\t(3 << 8)\n\n'
   '/* ---- global interrupt controller (GICR) --------------------------------- */\n'
   '#define GIMR\t\t\t\t(0x000 + GICR_BASE)\t/* global interrupt mask */\n'
   '#define GICR_BASE (RTL819X_SYSTEM_BASE + 0x3000)\n#define BSP_SW_IE (1 << 15)\n'
   '#define SIRR (RTL819X_SWCORE_BASE + 0x4204)\n#define TRXRDY (1 << 0)\n'
   '#define MSCR (RTL819X_SWCORE_BASE + 0x4410)\n#define MSCR_EN_L2 (1 << 0)\n'
   '#define SBFCR0 (RTL819X_SWCORE_BASE + 0x4500)\n#define PBFCR0 (RTL819X_SWCORE_BASE + 0x450C)\n#define GDSR0 (RTL819X_SWCORE_BASE + 0x6100)\n#define GDSR_PORT_CONG (RTL819X_SWCORE_BASE + 0x6104)\n'
   '#define DESC_OWNED_BIT 1u\n#define DESC_RISC_OWNED 0u\n#define DESC_SWCORE_OWNED 1u\n#define DESC_WRAP 2u\n#define PKTHDR_HWLOOKUP (1u << 7)\n'
   '#endif\n'
  )
  swnic_h_fixture=(
   '#ifndef _RTL819X_SWNIC_H\n#define _RTL819X_SWNIC_H\n'
   '#define NEW_NIC_MAX_RX_DESC_RING 6\n#define NEW_NIC_MAX_TX_DESC_RING 4\n'
   '#define RTL_NICRX_OK 0\n#define RTL_NICRX_NULL -1\n'
   '#define MBUF_USED 0x02\n#define MBUF_EOR 0x04\n#define MBUF_PKTHDR 0x08\n#define MBUF_EXT 0x10\n'
   '#define MBUF_USED_8197F 0x80\n#define PKTHDR_USED 0x0200\n#define PKTHDR_USED_8197F 0x8000\n#define PKT_INCOMING 0x1000\n#define PKT_OUTGOING 0x0800\n#define PKTHDR_BRIDGING 0x0040\n'
   'struct rtl_pktHdr { uint32 ph_mbuf; uint16 ph_asic0, ph_len, ph_reason, ph_asic1; uint8 ph_portlist, ph_orgtos; uint16 ph_flags, ph_flags2, ph_vlanId, ph_ipv6hdrlen; uint8 ph_ipbits, ph_ptpbits; uint32 ph_pending0, ph_pending1; };\n'
   'struct rtl_mBuf { uint32 m_next, m_pkthdr; uint8 m_reserved2, m_flags; uint16 m_len; uint32 m_data, m_extbuf; uint8 m_reserved[2]; uint16 m_extsize; uint32 skb, m_pending0; };\n'
   'typedef struct { uint16 vid, pid, len, priority, rxPri; void *input; } rtl_nicRx_info;\n'
   'typedef struct { uint16 vid, portlist, flags, txIdx, priority, tagport; } rtl_nicTx_info;\n'
   'int32 New_swNic_init(uint32 userNeedRxPkthdrRingCnt[NEW_NIC_MAX_RX_DESC_RING], uint32 userNeedTxPkthdrRingCnt[NEW_NIC_MAX_TX_DESC_RING], uint32 clusterSize);\n'
   'int32 New_swNic_send(void *skb, void *output, uint32 len, rtl_nicTx_info *nicTx);\n'
   'int32 New_swNic_receive(rtl_nicRx_info *info, int retryCount);\n'
   'int32 New_swNic_rxPending(void);\n'
   'int32 New_swNic_txDone(int idx);\n'
   'void New_swNic_freeRxBuf(void);\n'
   'void New_swNic_freeRings(void);\n\n'
   '#endif\n'
  )
  swnic_c_fixture=(
   '#ifdef __KERNEL__\n'
   '#include <linux/skbuff.h>\n'
   '#include <linux/netdevice.h>\n'
   '#include <linux/etherdevice.h>\n'
   '#include <linux/dma-mapping.h>\n'
   '#include <linux/ip.h>\n'
   '#include <linux/tcp.h>\n'
   '#endif\n'
   '#include "rtl819x_regs.h"\n#include "rtl819x_swnic.h"\n'
   '#define SUCCESS 0\n#define FAILED 1\n'
   'static int pid_dump;\n'
   'module_param(pid_dump, int, 0644);\n'
   'MODULE_PARM_DESC(pid_dump, "log source port/vid/asic0 for the next N RX frames (CPU-tag bring-up instrument)");\n\n'
   '/*\n * M7 FCS wedge signal: every large (>132 B) delivered frame gets its Ethernet\n'
   ' * FCS software-verified (EXCLUDE_CRC is clear, so ph_len includes the 4 FCS\n */\n'
   'u32 rtl819x_rx_fcs_ok, rtl819x_rx_fcs_fail;\n'
   '#define SMP_LOCK_ETH_XMIT(f) ((f)=0)\n#define SMP_UNLOCK_ETH_XMIT(f) ((void)(f))\n'
   '#define SMP_LOCK_ETH_RECV(f) ((f)=0)\n#define SMP_UNLOCK_ETH_RECV(f) ((void)(f))\n'
   '#define NEXT_IDX(N, R) (((N) + 1 == (R)) ? 0 : (N) + 1)\n'
   'static struct net_device *swnic_dev; static struct device *swnic_dmadev; uint32 size_of_cluster;\n'
   'struct ring_info { unsigned int skb; dma_addr_t dma; };\n'
   'struct coh { void *orig; dma_addr_t phys; size_t sz; };\n'
   '#define COH_V(c) ((c).orig)\n'
   'static bool rx_cluster_shinfo_sane(struct sk_buff *skb, uint32 j) { (void)skb; (void)j; return true; }\n'
   'static void *coh_alloc(struct coh *c, size_t sz) { c->orig = dma_alloc_coherent(swnic_dmadev, sz, &c->phys, 0); c->sz = sz; if (c->orig) memset(c->orig, 0, sz); return c->orig; }\n'
   'static void coh_free(struct coh *c)\n{\n\tif (c->orig) { dma_free_coherent(swnic_dmadev, c->sz, c->orig, c->phys); }\n\tc->orig = NULL; c->phys = 0; c->sz = 0;\n}\n\n'
   '/* ---- ring 0 state (the eth driver only uses ring 0) --------------------- */\n'
   'static struct coh rxPh, rxMb, rxRing, rxMring;\t/* pkthdr pool, mbuf pool, two rings */\n'
   'static struct coh txPh, txMb, txRing;\n'
   'static uint32 rxCnt, txCnt;\nstatic uint32 rxCurr;\t\t\t/* next rx pkthdr the CPU will inspect */\nstatic uint32 txCurr, txDoneIdx;\t/* tx produce / reclaim indices */\n'
   'static struct ring_info *rx_ri, *tx_ri;\n'
   'static inline struct rtl_pktHdr *RXPH(uint32 i) { return (struct rtl_pktHdr *)((u8 *)COH_V(rxPh) + i * sizeof(struct rtl_pktHdr)); }\n'
   'static inline struct rtl_mBuf *RXMB(uint32 i) { return (struct rtl_mBuf *)((u8 *)COH_V(rxMb) + i * sizeof(struct rtl_mBuf)); }\n'
   'static inline struct rtl_pktHdr *TXPH(uint32 i) { return (struct rtl_pktHdr *)((u8 *)COH_V(txPh) + i * sizeof(struct rtl_pktHdr)); }\n'
   'static inline struct rtl_mBuf *TXMB(uint32 i) { return (struct rtl_mBuf *)((u8 *)COH_V(txMb) + i * sizeof(struct rtl_mBuf)); }\n'
   'static inline volatile uint32 *RXR(void) { return (volatile uint32 *)COH_V(rxRing); }\n'
   'static inline volatile uint32 *RXMR(void) { return (volatile uint32 *)COH_V(rxMring); }\n'
   'static inline volatile uint32 *TXR(void) { return (volatile uint32 *)COH_V(txRing); }\n\n'
   'static inline uint32 RXPH_P(uint32 i) { return (uint32)rxPh.phys + i * sizeof(struct rtl_pktHdr); }\n'
   'static inline uint32 RXMB_P(uint32 i) { return (uint32)rxMb.phys + i * sizeof(struct rtl_mBuf); }\n'
   'static inline uint32 TXPH_P(uint32 i) { return (uint32)txPh.phys + i * sizeof(struct rtl_pktHdr); }\n'
   'static inline uint32 TXMB_P(uint32 i) { return (uint32)txMb.phys + i * sizeof(struct rtl_mBuf); }\n\n'
   'void New_swNic_setDev(struct net_device *dev)\n{\n\tswnic_dev = dev;\n\tswnic_dmadev = dev ? dev->dev.parent : NULL;\n}\n'
   'static unsigned char *alloc_rx_buf(void **pskb, u32 size, dma_addr_t *pdma) {\n'
   '\tstruct sk_buff *s = netdev_alloc_skb(swnic_dev, size); if (!s) return NULL; dma_addr_t d = dma_map_single(swnic_dmadev, s->data, size, DMA_FROM_DEVICE); *pskb = s; if (pdma) *pdma = d; return (unsigned char *)(uintptr_t)d;\n}\n'
   'static void free_all_coherent(void)\n{\n'
   '\tcoh_free(&rxPh); coh_free(&rxMb); coh_free(&rxRing); coh_free(&rxMring);\n'
   '\tcoh_free(&txPh);\n\tcoh_free(&txMb);\n\tcoh_free(&txRing);\n'
   '\tkfree(rx_ri);\trx_ri = NULL;\n\tkfree(tx_ri);\ttx_ri = NULL;\n}\n\n'
   'int32 New_swNic_init(uint32 userNeedRxPkthdrRingCnt[NEW_NIC_MAX_RX_DESC_RING],\n'
   '\t\t     uint32 userNeedTxPkthdrRingCnt[NEW_NIC_MAX_TX_DESC_RING],\n'
   '\t\t     uint32 clusterSize)\n{\n'
   '\tvolatile uint32 *rr, *mr, *tr;\n\tuint32 j;\n\n'
   '\tBUILD_BUG_ON(sizeof(struct rtl_pktHdr) != 32);\n'
   '\tBUILD_BUG_ON(sizeof(struct rtl_mBuf) != 32);\n\n'
   '\t/* No lock: New_swNic_init() runs from ndo_open before napi/timer start,\n'
   '\t * so there is no concurrent receive; and the allocations below may sleep\n'
   '\t * (dma_alloc_coherent/GFP_KERNEL), which must not happen under the\n'
   '\t * irq-off Rx spinlock. */\n'
   '\tsize_of_cluster = clusterSize;\n\trxCnt = userNeedRxPkthdrRingCnt[0];\n\ttxCnt = userNeedTxPkthdrRingCnt[0];\n\n'
   '\t/* Allocate the pools + rings once (a re-open after New_swNic_freeRings()\n'
   '\t * finds them NULL and re-allocates). */\n'
   '\tif (!rxPh.orig) {\n'
   '\t\tif (!coh_alloc(&rxPh, rxCnt * sizeof(struct rtl_pktHdr)) || !coh_alloc(&rxMb, rxCnt * sizeof(struct rtl_mBuf)) || !coh_alloc(&rxRing, rxCnt * sizeof(uint32)) || !coh_alloc(&rxMring, rxCnt * sizeof(uint32)) || !coh_alloc(&txPh, txCnt * sizeof(struct rtl_pktHdr)) || !coh_alloc(&txMb, txCnt * sizeof(struct rtl_mBuf)) || !coh_alloc(&txRing, txCnt * sizeof(uint32))) goto err_out;\n'
   '\t\trx_ri = kcalloc(rxCnt, sizeof(*rx_ri), GFP_KERNEL); tx_ri = kcalloc(txCnt, sizeof(*tx_ri), GFP_KERNEL);\n'
   '\t}\n'
   '\trr = RXR(); mr = RXMR(); tr = TXR();\n'
   '\tfor (j = 0; j < txCnt; j++) {\n'
   '\t\tstruct rtl_pktHdr *ph = TXPH(j);\n'
   '\t\tstruct rtl_mBuf *mb = TXMB(j);\n\n'
   '\t\tph->ph_mbuf = TXMB_P(j);\n'
   '\t\tph->ph_len = 0;\n'
   '\t\tph->ph_flags = PKTHDR_USED | PKT_OUTGOING;\n'
   '\t\t(void)mb;\n'
   '\t\ttr[j] = TXPH_P(j) | DESC_RISC_OWNED;\n'
   '\t}\n'
   '\tfor (j = 0; j < rxCnt; j++) { void *skb = NULL; dma_addr_t dma = 0; if (rx_ri[j].skb) { struct sk_buff *stale = (struct sk_buff *)(uintptr_t)rx_ri[j].skb; if (rx_ri[j].dma) dma_unmap_single(swnic_dmadev, rx_ri[j].dma, size_of_cluster, DMA_FROM_DEVICE); dev_kfree_skb_any(stale); rx_ri[j].skb = 0; rx_ri[j].dma = 0; } alloc_rx_buf(&skb, clusterSize, &dma); rx_ri[j].skb = (unsigned int)(uintptr_t)skb; rx_ri[j].dma = dma; rr[j] = RXPH_P(j) | DESC_SWCORE_OWNED; mr[j] = RXMB_P(j) | DESC_SWCORE_OWNED; }\n'
   '\trxCurr = 0; txCurr = 0; txDoneIdx = 0;\n\twmb();\n\n'
   '\t/* ---- program the CPU-interface ring registers (physical bases) ------ */\n'
   '\tREG32(CPUTPDCR0) = (uint32)txRing.phys;\n\tREG32(CPURPDCR0) = (uint32)rxRing.phys;\n'
   '\t/* Unused rx rings 1..5: point at ring 0 (valid memory) so a stray\n'
   '\t * priority selection can never hit a null/stale pointer. The switch\n'
   '\t * defaults to ring 0, so these are not normally advanced. */\n'
   '\tREG32(CPURPDCR1) = (uint32)rxRing.phys;\n\tREG32(CPURPDCR2) = (uint32)rxRing.phys;\n'
   '\tREG32(CPURPDCR3) = (uint32)rxRing.phys;\n\tREG32(CPURPDCR4) = (uint32)rxRing.phys;\n'
   '\tREG32(CPURPDCR5) = (uint32)rxRing.phys;\n\tREG32(CPURMDCR0) = (uint32)rxMring.phys;\n\n'
   '\treturn SUCCESS;\n\nerr_out:\n\tNew_swNic_freeRings();\n\treturn -EINVAL;\n}\n'
   '/*\n * peek (single volatile read); a false negative just defers to the next IRQ. */\n'
   'int32 New_swNic_rxPending(void)\n{\n\tvolatile uint32 *rr = RXR();\n\n\treturn (rr[rxCurr] & DESC_OWNED_BIT) == DESC_RISC_OWNED;\n}\n\n'
   'int32 New_swNic_receive(rtl_nicRx_info *info, int retryCount)\n{\n'
   '\tunsigned long flags = 0;\n\tvolatile uint32 *rr, *mr;\n\tint loops = 0;\n\n'
   '\tSMP_LOCK_ETH_RECV(flags);\n\trr = RXR();\n\tmr = RXMR();\n'
   '\tif (0) {\n'
   '\t\tstruct rtl_mBuf *mb = NULL;\n\t\tstruct sk_buff *r_skb;\n\t\tvoid *nskb = NULL;\n\t\tdma_addr_t ndma = 0;\n\t\tunsigned char *nbuf;\n\t\tuint32 idx = 0, len = 0;\n'
   '\t\t{\n'
   '\t\t}\n\n'
   '\t\t/* Belt-and-suspenders: never skb_put an implausible length. */\n'
   '\t\tif (len < 15 || len > size_of_cluster) {\n'
   '\t\t\tmb->m_len = 0;\n'
   '\t\t\twmb();\n'
   '\t\t\tmr[idx] |= DESC_SWCORE_OWNED;\n'
   '\t\t}\n\n'
   '\t\tr_skb = (struct sk_buff *)(uintptr_t)rx_ri[idx].skb;\n'
   '\t\tif (!r_skb) {\t\t/* should not happen */\n'
   '\t\t\tmb->m_len = 0;\n'
   '\t\t\twmb();\n'
   '\t\t\tmr[idx] |= DESC_SWCORE_OWNED;\n'
   '\t\t}\n\n'
   '\t\t/* Allocate the replacement cluster before releasing this one. */\n'
   '\t\tnbuf = alloc_rx_buf(&nskb, size_of_cluster, &ndma);\n'
   '\t\tif (!nbuf) {\n'
   '\t\t\t/* out of buffers: leave the frame, don\'t advance */\n'
   '\t\t\tSMP_UNLOCK_ETH_RECV(flags);\n'
   '\t\t\treturn RTL_NICRX_NULL;\n'
   '\t\t}\n'
   '\t\t(void)r_skb;\n'
   '\t}\n'
   '\t(void)info; (void)retryCount; (void)rr; (void)mr; (void)loops;\n'
   '\tSMP_UNLOCK_ETH_RECV(flags);\n\treturn RTL_NICRX_NULL;\n}\n\n'
   'static int32 _New_swNic_send(void *skb, void *output, uint32 len,\n\t\t\t     rtl_nicTx_info *nicTx)\n{\n'
   '\tvolatile uint32 *tr = TXR();\n\tstruct rtl_pktHdr *ph;\n\tstruct rtl_mBuf *mb;\n\tuint32 idx = txCurr, next;\n\n'
   '\tnext = NEXT_IDX(idx, txCnt);\n\tif (next == txDoneIdx)\n\t\treturn FAILED;\t\t\t/* ring full */\n'
   '\tif ((tr[idx] & DESC_OWNED_BIT) != DESC_RISC_OWNED)\n\t\treturn FAILED;\t\t\t/* slot not reclaimed yet */\n\n'
   '\tph = TXPH(idx); mb = TXMB(idx); (void)ph; (void)mb; (void)len; (void)nicTx;\n'
   '\ttx_ri[idx].skb = (unsigned int)(uintptr_t)skb;\n'
   '\ttx_ri[idx].dma = (dma_addr_t)(uintptr_t)output;\n\n'
   '\t/* Publish descriptor contents, then hand the slot to the switch core. */\n'
   '\twmb();\n'
   '\ttr[idx] |= DESC_SWCORE_OWNED;\n'
   '\ttxCurr = next;\n\n'
   '\t/* Ring the Tx doorbell (8197F: clear bit29 first, per vendor). */\n'
   '\tREG32(CPUICR) = REG32(CPUICR) & ~(1u << 29);\n'
   '\tREG32(CPUICR) |= TXFD;\n'
   '\treturn SUCCESS;\n'
   '}\n\n'
   'int32 New_swNic_send(void *skb, void *output, uint32 len, rtl_nicTx_info *nicTx)\n{\n\tint ret;\n\tret = _New_swNic_send(skb, output, len, nicTx);\n\treturn ret;\n}\n'
   'int32 New_swNic_txDone(int idx)\n{\n'
   '\tunsigned long flags = 0;\n\tvolatile uint32 *tr;\n\tint loops = 0;\n\n'
   '\tSMP_LOCK_ETH_XMIT(flags);\n\ttr = TXR();\n\n'
   '\twhile (txDoneIdx != txCurr) {\n\t\tstruct sk_buff *skb;\n\n'
   '\t\tif (++loops > (int)txCnt) {\n\t\t\tbreak;\n\t\t}\n\n'
   '\t\t/* still switch-owned -> not yet transmitted, stop here */\n'
   '\t\tif ((tr[txDoneIdx] & DESC_OWNED_BIT) != DESC_RISC_OWNED)\n\t\t\tbreak;\n\n'
   '\t\tskb = (struct sk_buff *)(uintptr_t)tx_ri[txDoneIdx].skb;\n\t\tif (skb) {\n'
   '\t\t\tif (tx_ri[txDoneIdx].dma)\n'
   '\t\t\t\tdma_unmap_single(swnic_dmadev, tx_ri[txDoneIdx].dma,\n'
   '\t\t\t\t\t\t skb->len, DMA_TO_DEVICE);\n'
   '\t\t\tSMP_UNLOCK_ETH_XMIT(flags);\n\t\t\tdev_kfree_skb_any(skb);\n'
   '\t\t\tSMP_LOCK_ETH_XMIT(flags);\n\t\t\ttx_ri[txDoneIdx].skb = 0;\n\t\t\ttx_ri[txDoneIdx].dma = 0;\n\t\t\tTXMB(txDoneIdx)->skb = 0;\n\t\t}\n\n'
   '\t\ttxDoneIdx = NEXT_IDX(txDoneIdx, txCnt);\n\t}\n\n'
   '\tSMP_UNLOCK_ETH_XMIT(flags);\n\t(void)idx;\n\treturn 0;\n}\n'
   'void New_swNic_freeRxBuf(void) { uint32 j; txCurr = txDoneIdx = 0; if (rx_ri) { for (j = 0; j < rxCnt; j++) { struct sk_buff *s = (struct sk_buff *)(uintptr_t)rx_ri[j].skb; if (s) { dev_kfree_skb_any(s); rx_ri[j].skb = 0; } } } rxCurr = 0; }\n'
   'void New_swNic_freeRings(void) { uint32 j; New_swNic_freeRxBuf(); if (tx_ri) { for (j = 0; j < txCnt; j++) { struct sk_buff *s = (struct sk_buff *)(uintptr_t)tx_ri[j].skb; if (s) { dev_kfree_skb_any(s); tx_ri[j].skb = 0; } } } free_all_coherent(); }\n'
  )
  eth_fixture=(
   '#ifdef __KERNEL__\n'
   '#include <linux/if_vlan.h>\t/* __vlan_hwaccel_put_tag / skb_vlan_tag_* (M6.2) */\n'
   '#include <linux/delay.h>\t/* msleep/udelay: M7 fabric-reset sequencing */\n'
   '#include <asm/mipsregs.h>\t/* clear_c0_status / set_c0_status / STATUSF_IP4 */\n'
   '\n'
   '#include "rtl819x_regs.h"\n'
   '#include "rtl819x_swnic.h"\n'
   '#endif\n'
   '/*\n'
   ' * fabric_reset=3 (see the New_swNic_init + rtl865x_start pair), so there is nothing\n'
   ' * left to re-arm by hand. */\n'
   'int rtl8367s_cpu_tag_enable(void);\t/* drivers/net/phy/rtl8367b.c */\n'
   '\n'
   '/* ---- CPU-tag ("port0 router") mode: the vendor\'s 8197F + 8367R arrangement ----\n'
   ' * This is now the ONLY model. It replicates what the vendor SDK does for exactly this\n'
   ' */\n'
   'static int trunk_pause = 2;\n'
   'module_param(trunk_pause, int, 0644);\n'
   'MODULE_PARM_DESC(trunk_pause, "RGMII-trunk 802.3x pause: 2=force OFF (default, A-2 residual fix), 1=force on (bench A/B collapse), 0=leave loader value");\n\n'
   '/* 8367S half of the trunk-pause fix (rtl8367b.c; CONFIG_RTL8367B_PHY=y, so\n'
   ' * this built-in <-> built-in reference links into vmlinux). */\n'
   'extern int rtl8367s_trunk_pause_set(int on);\n\n'
   'static void rtl865x_start(void)\n{\n'
   '\t/*\n'
   '\t * fabric snapshot at the end of this function so a fabric_reset\n'
   '\t * restores the corrected value rather than the loader\'s.\n'
   '\t */\n'
   '\tREG32(CPUICR1) |= (1u << 1);\n\n'
   '\t/* Enable Tx/Rx, 128-word Lexra bus burst, 2048-byte mbufs. */\n'
   '\tREG32(CPUICR) = TXCMD | RXCMD | BUSBURST_128WORDS | MBUF_2048BYTES;\n'
   '\t{\n\t\tint q;\n\t\tfor (q = 0; q <= 5; q++)\n'
   '\t\t\tREG32(PBFCR0 + q * 0x04) = (0x003Cu << 16) | 0x005Au;\n\t}\n\n'
   '\t/* Kick the switch core into normal Tx/Rx. */\n'
   '\tREG32(SIRR) = TRXRDY;\n\n'
   '\t/*\n\t * M6.6 KNOWN-OPEN (A-2): sustained max-rate ROUTED bulk (~700 Mbit/s iperf3\n\t */\n\t{\n'
   '\t\t/*\n'
   '\t\t * hangs right at \'br-lan forwarding\' (the intermittent mode-2 freeze).\n'
   '\t\t * This is the same "frames flow before the CPU path is ready" hazard\n'
   '\t\t * the trap-to-CPU comment above warns about. */\n'
   '\t\tREG32(GIMR) |= BSP_SW_IE;\n'
   '\t\tset_c0_status(STATUSF_IP4);\n\n'
   '\t\t/* --- RGMII trunk (port0 <-> external RTL8367S) cold bring-up ---\n'
   '\t\t * #14: FULL replica of the loader\'s init_97f_8367r (RE\'d: init\n'
   '\t\t * in exactly this test, which is why every step below is loader-exact. */\n'
   '\t\t{\n\t\t\tu32 v;\n\n'
   '\t\t\t/* 1. board RGMII pad mux/drive (loader value) */\n'
   '\t\t\tREG32(0xB8000850) =\n\t\t\t\t(REG32(0xB8000850) & 0x019FFFFF) | 0xDA600000;\n'
   '\t\t\t/* 2. MACCR CF_SYSCLK_SEL (bits[13:12]=01) + MACCR1 bit0 */\n'
   '\t\t\tREG32(RTL819X_SWCORE_BASE + 0x4000) |= (1u << 12);\n'
   '\t\t\tREG32(RTL819X_SWCORE_BASE + 0x4058) |= (1u << 0);\n'
   '\t\t\t/* 3. EXTPCR0 bits[19:16] = 0x8 (stock init_8367r) */\n'
   '\t\t\tv = REG32(RTL819X_SWCORE_BASE + 0x5108);\n'
   '\t\t\tREG32(RTL819X_SWCORE_BASE + 0x5108) =\n\t\t\t\t(v & ~(0xFu << 16)) | (0x8u << 16);\n'
   '\t\t\t/* 4. P0GMIICR: GMAC=RGMII (bits[24:23]=0), loader fields\n'
   '\t\t\t * bits[17:16]=3 + bits[15:8]=0x7d, delays TX(bit4)+RX=5.\n'
   '\t\t\t * Conf_done (bit6) stays CLEAR here \u2014 latched LAST, after\n'
   '\t\t\t * the settle, exactly like the loader.\n'
   '\t\t\t *\n'
   '\t\t\t * CPU-tag mode: the vendor\'s 8197F+8367R arrangement, copied\n'
   '\t\t\t * from init_8197f_p0() (sdk rtl865x_asicL2.c:6408):\n'
   '\t\t\t *   P0GMIICR |= (3 << CF_SEL_RGTXC_OFFSET);\n'
   '\t\t\t *   P0GMIICR |= (CFG_CPUC_TAG | CFG_TX_CPUC_TAG);  bits 25,26\n'
   '\t\t\t *   MACCR1   |= PORT0_ROUTER_MODE;                 bit0 (step 2)\n'
   '\t\t\t * The SoC MAC then inserts/strips the 4-byte 0x8899 tag in\n'
   '\t\t\t * HARDWARE, so the RX descriptor\'s spa carries the real jack\n'
   '\t\t\t * and TX can name a destination port. Conf_done still latches\n'
   '\t\t\t * last, below \u2014 that ordering is what the loader relies on. */\n'
   '\t\t\tv = REG32(RTL819X_SWCORE_BASE + 0x414C);\n'
   '\t\t\tv &= ~((3u << 25) | (3u << 23) | (3u << 18) |\n\t\t\t       (3u << 16) | (0xFFu << 8) | 0xFFu);\n'
   '\t\t\tv |= (3u << 16) | (0x7Du << 8) | (1u << 4) | (5u << 0);\n'
   '\t\t\tv |= (3u << 25) | (3u << 18);\t/* CFG_CPUC_TAG|CFG_TX_CPUC_TAG, CF_SEL_RGTXC */\n'
   '\t\t\tREG32(RTL819X_SWCORE_BASE + 0x414C) = v;\n'
   '\t\t\t/* 5. PITCR port0 = RGMII (default UTP!) */\n'
   '\t\t\tif (rtl8367s_trunk_pause_set(trunk_pause == 1) < 0)\n'
   '\t\t\t\tpr_err("rtl819x trunk-pause: 8367S SMI not probed \u2014 SoC side only (re-apply: eth0 down/up)\\n");\n'
   '\t\t}\n'
   '\t\tpr_err("rtl819x trunk-post: PITCR=%08x P0GMIICR=%08x MACCR=%08x PCRP0=%08x\\n",\n'
   '\t\t       REG32(RTL819X_SWCORE_BASE + 0x4100),\n'
   '\t\t       REG32(RTL819X_SWCORE_BASE + 0x414C),\n'
   '\t\t       REG32(RTL819X_SWCORE_BASE + 0x4000),\n'
   '\t\t       REG32(RTL819X_SWCORE_BASE + 0x4104));\n\n'
   '\t\tREG32(MSCR) |= MSCR_EN_L2;\t\t/* global L2 forwarding enable (LAST) */\n'
   '\t}\n\n'
   '\t/* Bring-up self-diagnosis (readable over ssh via `dmesg`): on a dead-RX\n'
   '\t * boot the ring base still latches into CPURPDCR0 but CPUIISR never accrues\n'
   '\t * RX_DONE \u2014 that distinguishes an engine wedge from a fabric-silent path. */\n'
   '\tpr_err("rtl819x bringup: CPUICR=%08x CPURPDCR0=%08x CPUIISR=%08x DMA_CR0=%08x MSCR=%08x GDSR0=%08x SBFCR0=%08x CPUICR1=%08x\\n",\n'
   '\t       REG32(CPUICR), REG32(CPURPDCR0), REG32(CPUIISR), REG32(DMA_CR0), REG32(MSCR),\n'
   '\t       REG32(GDSR0), REG32(SBFCR0), REG32(CPUICR1));\n\n'
   '\t/* M7: latch the known-good fabric config ONCE, at the end of the first\n'
   '\t * successful bring-up (loader groundwork + this function\'s programming,\n'
   '\t */\n}\n\n'
   'static void rtl865x_down(void)\n{\n'
   '\tREG32(CPUIIMR) = 0;\n'
   '\tREG32(CPUIISR) = REG32(CPUIISR);\n'
   '\tREG32(GIMR) &= ~BSP_SW_IE;\n'
   '\tREG32(CPUICR) = 0;\n'
   '\tREG32(SIRR) = 0;\n'
   '}\n\n'
   'static irqreturn_t rtl819x_eth_isr(int irq, void *dev_id)\n{\n'
   '\tstruct rtl819x_eth_priv *priv = (struct rtl819x_eth_priv *)dev_id;\n\tu32 status;\n\n'
   '\tstatus = readl(priv->base + R_CPUIISR);\n'
   '\t{ static u32 isr_n; if (!(isr_n++ & 0x7ff)) pr_info("rtl819x isr#%u st=%08x\\n", isr_n, status); }\n\n'
   '\t/*\n\t * Mask at BOTH the CPU-iface (CPUIIMR) AND the global controller\n\t */\n\t(void)irq; return 0;\n}\n\n'
   'static void rtl819x_hang_work(struct work_struct *w)\n{\n'
   '\tstruct rtl819x_eth_priv *priv = g_eth_priv;\n'
   '\tint mode = 0;\n'
   '\tuint32 rxcnt[NEW_NIC_MAX_RX_DESC_RING] = { 16, 0, 0, 0, 0, 0 };\n'
   '\tuint32 txcnt[NEW_NIC_MAX_TX_DESC_RING] = { 16, 0, 0, 0 };\n'
   '\t(void)w;\n'
   '\tif (mode >= 3)\n'
   '\t\trtl819x_fabric_full_reset();\n\n'
   '\tNew_swNic_init(rxcnt, txcnt, RTL819X_CLUSTER_SIZE);\n'
   '\trtl865x_start();\n\n'
   '\tnetif_wake_queue(priv->dev);\n'
   '\tnapi_enable(&priv->napi);\n'
   '\tmod_timer(&priv->rx_timer, jiffies + RTL819X_WATCHDOG_INTERVAL);\n'
   '\tmutex_unlock(&rtl865x_hal_lock);\n\n'
   '\tif (mode >= 3) {\n'
   '\t}\n'
   '}\n\n'
   'static void rtl819x_hang_check(struct rtl819x_eth_priv *priv)\n{\n'
   '\t{\n'
   '\t\tstatic unsigned long stall_prev_rx;\n'
   '\t\tstatic int stall_win, stall_hits;\n'
   '\n'
   '\t\tif (++stall_win >= 256) {\t/* ~2.5s @ ~10ms ticks, as above */\n'
   '\t\t\tu32 gd = REG32(GDSR0);\n'
   '\t\t\tunsigned int used = (gd & GDSR0_USEDDSC_MASK) >> 16;\n'
   '\t\t\tunsigned long rx = priv->dev->stats.rx_packets;\n'
   '\n'
   '\t\t\tstall_win = 0;\n'
   '\n'
   '\t\t\tif (used > 256 && rx == stall_prev_rx)\n'
   '\t\t\t\tstall_hits++;\n'
   '\t\t\telse\n'
   '\t\t\t\tstall_hits = 0;\n'
   '\t\t\tstall_prev_rx = rx;\n'
   '\t\t\tg_last_stall_hits = stall_hits;\n'
   '\t\t}\n'
   '\t}\n'
   '\t{\n'
   '\t\tstatic int hang_cnt;\n'
   '\t\tstatic u32 hang_last_rx, hang_last_tx;\n'
   '\t\tu32 rxd = 0, txd = 0;\n'
   '\thang_last_rx = rxd;\n'
   '\thang_last_tx = txd;\n'
   '\n'
   '\tif (hang_cnt >= 3) {\t\t\t/* ~3s: RX frozen while TX active */\n'
   '\t\thang_cnt = 0;\n'
   '\t\t/*\n'
   '\t\t * M6.6: this "RXptr frozen + TXptr moving" gate false-positives in the\n'
   '\t\t */\n'
   '\t}\n'
   '\t\t(void)hang_last_rx; (void)hang_last_tx;\n'
   '\t}\n'
   '}\n\n'
   'static int rtl819x_eth_poll(struct napi_struct *napi, int budget)\n{\n'
   '\tstruct net_device *dev = g_ndev;\n\tint rx_done = 0;\n'
   '\t/*\n\t * otherwise build to the wedge threshold. A pure read; idle-safe. */\n'
   '\tREG32(GDSR_PORT_CONG);\n\n'
   '\t/* Reclaim finished Tx descriptors and unblock the queue. */\n'
   '\tNew_swNic_txDone(0);\n'
   '\tif (netif_queue_stopped(dev))\n'
   '\t\tnetif_wake_queue(dev);\n\n'
   '\twhile (rx_done < budget) {\n\t\trtl_nicRx_info info;\n\t\tstruct sk_buff *skb;\n'
   '\t\tmemset(&info, 0, sizeof(info));\n\t\tif (New_swNic_receive(&info, 0) != RTL_NICRX_OK) break;\n'
   '\t\tskb = (struct sk_buff *)info.input;\n\t\tif (!skb) break;\n\t\t{\n'
   '\t\t\tif (skb->protocol == htons(ETH_P_8021Q)) {\n'
   '\t\t\t\tskb = skb_vlan_untag(skb);\t/* -> hwaccel tag = real vid */\n'
   '\t\t\t\tif (!skb) { dev->stats.rx_dropped++; continue; }\n'
   '\t\t\t} else {\n'
   '\t\t\t\t__vlan_hwaccel_put_tag(skb, htons(ETH_P_8021Q), 2);\n'
   '\t\t\t}\n\t\t}\n\t\tnapi_gro_receive(napi, skb);\n\t\trx_done++;\n'
   '\t}\n\n'
   '\t/* M6.3: NAPI complete -> re-arm the switch NIC IRQ the ISR masked (CPUIIMR\n'
   '\t * + CP0 IP4). */\n'
   '\tif (rx_done < budget) {\n'
   '\t\tnapi_complete_done(napi, rx_done);\n'
   '\t\tREG32(CPUIISR) = REG32(CPUIISR);\n'
   '\t\tREG32(CPUIIMR) = NIC_IIMR;\n'
   '\t\tREG32(GIMR) |= BSP_SW_IE;\n'
   '\t\tset_c0_status(STATUSF_IP4);\n'
   '\t\t/*\n'
   '\t\t * M6.3b race-close: a frame can land between the New_swNic_receive()\n'
   '\t\t * that returned "empty" above and the CPUIISR ack here. The ack (W1C)\n'
   '\t\t * clears that frame\'s RX_DONE, so its IRQ is lost until the ~10ms\n'
   '\t\t * watchdog - and under sustained load these losses compound, starving\n'
   '\t\t * napi until the CPU-port queue congests and the fabric hard-wedges\n'
   '\t\t * (observed: rx_pkts frozen while polls continue). Re-peek the ring\n'
   '\t\t * and re-schedule napi if a frame is already waiting. */\n'
   '\t\tif (New_swNic_rxPending())\n'
   '\t\t\tnapi_schedule(napi);\n'
   '\t}\n\n'
   '\t/* Liveness heartbeat (~every 10s @ HZ=100): if this stops, the box wedged.\n\t */\n'
   '\t{\n'
   '\t\tstatic unsigned long pc;\n'
   '\t\tu32 gd = REG32(GDSR0);\n'
   '\t\tunsigned int used = (gd & GDSR0_USEDDSC_MASK) >> 16;\n'
   '\t\tbool runout = !!(gd & GDSR0_DSCRUNOUT);\n'
   '\t\tbool pressure = runout || used > 256;\n'
   '\t\tbool beat;\n'
   '\n'
   '\t\t/* \u2605 Increment UNCONDITIONALLY. This used to sit in the third operand\n'
   '\t\t */\n'
   '\t\tbeat = !(++pc & 0x3ff);\n'
   '\t\tif (pressure)\n'
   '\t\t\tpr_err_ratelimited("rtl819x DP: PRESSURE poll#%lu rx_done=%d rx_pkts=%lu CPUIISR=%08x USEDDSC=%u runout=%d\\n",\n'
   '\t\t\t\t\t   pc, rx_done, dev->stats.rx_packets,\n'
   '\t\t\t\t\t   REG32(CPUIISR), used, runout);\n'
   '\t\telse if (beat)\n'
   '\t\t\tpr_err("rtl819x DP: poll#%lu rx_done=%d rx_pkts=%lu CPUIISR=%08x USEDDSC=%u runout=%d\\n",\n'
   '\t\t\t       pc, rx_done, dev->stats.rx_packets, REG32(CPUIISR),\n'
   '\t\t\t       used, runout);\n'
   '\t}\n\treturn rx_done;\n}\n\n'
   'static netdev_tx_t rtl819x_eth_xmit(struct sk_buff *skb, struct net_device *dev)\n{\n'
   '\trtl_nicTx_info nicTx;\n'
   '\tdma_addr_t dma;\n'
   '\tunsigned int len = skb->len;\n\n'
   '\tpr_err_once("rtl819x DP: first TX (len=%u)\\n", len);\n\n'
   '\tdma = dma_map_single(dev->dev.parent, skb->data, len, DMA_TO_DEVICE);\n'
   '\tif (dma_mapping_error(dev->dev.parent, dma)) {\n'
   '\t\tdev_kfree_skb_any(skb);\n'
   '\t\tdev->stats.tx_dropped++;\n'
   '\t\treturn NETDEV_TX_OK;\n'
   '\t}\n\n'
   '\tmemset(&nicTx, 0, sizeof(nicTx));\n\tnicTx.txIdx = 0;\n'
   '\t/*\n'
   '\t * v18: direct-port flood instead of HWLOOKUP. v17 proved the box RXes hal\'s\n'
   '\t * ARPs and sends replies, but HWLOOKUP UNICAST replies get dropped in the\n'
   '\t * switch and never reach hal\'s wire (while HWLOOKUP broadcast DID reach\n'
   '\t * hal). So egress every CPU frame directly to the physical ports 0-5\n'
   '\t * (tx_dp=0x3F) in VLAN 9 \u2014 this includes the RTL8367R uplink port, mirrors\n'
   '\t * the broadcast path that reached hal, and EXCLUDES the CPU port (bit6) so\n'
   '\t * the frame can\'t loop back to us. VLAN 9 egress is untagged (see\n'
   '\t * rtl865x_start) so the RTL8367R gets clean frames.\n'
   '\t * (M6.5 note: narrowing this is INEFFECTIVE - the switch floods CPU frames\n'
   '\t * by VLAN *membership*, ignoring this portlist; see auto-memory.)\n'
   '\t */\n'
   '\tnicTx.portlist = 0x3F;\n'
   '\t/*\n'
   '\t * VID from the netdev\'s hwaccel VLAN tag \u2014 eth0.2 (LAN) -> VID 2,\n'
   '\t * eth0.1 (WAN) -> VID 1 (the M6.6 Fork A VLAN plan); an untagged frame\n'
   '\t * (bare eth0) defaults to the LAN VID. The trunk ports egress tagged\n'
   '\t * (rtl865x_start) so the external RTL8367S routes each frame to the\n'
   '\t * correct jack by VID.\n'
   '\t * Bug #13 requirement: ph_vlanId must name a VID whose SoC VLAN member\n'
   '\t * mask covers the 0x3F portlist \u2014 only VID 2 (LAN) and VID 1 (WAN) are\n'
   '\t * installed (sw_add_vlan, members 0x7F, trunk egress TAGGED), and the\n'
   '\t * external RTL8367S only carries those two across the trunk. The old\n'
   '\t * fallback, the stale M6.2 vid 9, has had NO VLAN table entry since\n'
   '\t * Fork A, so untagged bare-eth0 TX rode a VID with a 0/garbage member\n'
   '\t * mask and an unknown tag downstream.\n'
   '\t */\n'
   '\tif (skb_vlan_tag_present(skb))\n\t\tnicTx.vid = skb_vlan_tag_get(skb) & 0xfff;\n'
   '\telse\n\t\tnicTx.vid = 2;\n'
   '\tnicTx.flags = 0;\t/* direct-TX: swnic adds PKTHDR_USED_8197F|PKT_OUTGOING */\n\n'
   '\tif (New_swNic_send(skb, (void *)(uintptr_t)dma, len, &nicTx) != 0) {\n'
   '\t\tdma_unmap_single(dev->dev.parent, dma, len, DMA_TO_DEVICE);\n'
   '\t\tnetif_stop_queue(dev);\n'
   '\t\treturn NETDEV_TX_BUSY;\n'
   '\t}\n\n'
   '\tdev->stats.tx_packets++;\n'
   '\treturn NETDEV_TX_OK;\n}\n\n'
   'static int rtl819x_eth_open(struct net_device *dev)\n{\n'
   '\tstruct rtl819x_eth_priv *priv = g_eth_priv;\n'
   '\t/* M6.3: the RX IRQ now drives napi; keep the timer only as a slow (~100ms)\n'
   '\t * missed-IRQ watchdog so a lost interrupt can\'t wedge RX. M6.5: the timer\n'
   '\t * also runs the fabric-wedge detector, which kicks this work to recover. */\n'
   '\tINIT_WORK(&priv->hang_work, rtl819x_hang_work);\n'
   '\ttimer_setup(&priv->rx_timer, rtl819x_rx_timer, 0);\n'
   '\tmod_timer(&priv->rx_timer, jiffies + RTL819X_WATCHDOG_INTERVAL);\n\n'
   '\tnetif_start_queue(dev);\n\n'
   '\t/* M6.6 Phase 3: arm conntrack HW-NAT offload now the datapath is up (no-op\n\t */\n'
   '\treturn 0;\n}\n\n'
   'static int rtl819x_eth_close(struct net_device *dev)\n{\n'
   '\tstruct rtl819x_eth_priv *priv = g_eth_priv;\n'
   '\t(void)dev;\n'
   '\t/*\n'
   '\t * timer when it finishes, so the old order (timer first) could leave a\n'
   '\t * live timer behind. A work queued after this point no-ops on\n'
   '\t * !netif_running(). */\n'
   '\tcancel_work_sync(&priv->hang_work);\n'
   '\tdel_timer_sync(&priv->rx_timer);\n'
   '\tnapi_disable(&priv->napi);\n'
   '\treturn 0;\n}\n\n'
   'static int rtl819x_eth_probe(struct platform_device *pdev)\n{\n'
   '\tstruct rtl819x_eth_priv *priv = g_eth_priv;\n'
   '\tif (0)\n\t\t;\n\telse\n'
   '\t\teth_hw_addr_random(dev);\n\n'
   '\tNew_swNic_setDev(dev);\n'
   '\tplatform_set_drvdata(pdev, dev);\n\n'
   '\treturn 0;\n}\n'
  )
  rtl8367b_fixture=(
   '/*\n'
   ' * rtl8367b fixture\n'
   ' */\n'
   'static int rtl8367b_read_phy_reg(struct rtl8366_smi *smi, u32 phy_addr, u32 phy_reg, u32 *val)\n'
   '{\n'
   '\tu32 data = 0;\n'
   '\tint timeout = 3;\n'
   '\t(void)phy_addr; (void)phy_reg;\n'
   '\twhile (1) {\n'
   '\t\trtl8366_smi_read_reg(smi, 0x1f00, &data);\n'
   '\t\tif ((data & RTL8367B_IA_STATUS_PHY_BUSY) == 0)\n'
   '\t\t\tbreak;\n'
   '\n'
   '\t\tif (timeout--) {\n'
   '\t\t\tdev_err(smi->parent, "phy read timed out\\n");\n'
   '\t\t\treturn -ETIMEDOUT;\n'
   '\t\t}\n'
   '\t}\n'
   '\t*val = data;\n'
   '\treturn 0;\n'
   '}\n\n'
   'static int rtl8367b_write_phy_reg(struct rtl8366_smi *smi, u32 phy_addr, u32 phy_reg, u32 val)\n'
   '{\n'
   '\tu32 data = 0;\n'
   '\tint timeout = 3;\n'
   '\t(void)phy_addr; (void)phy_reg; (void)val;\n'
   '\twhile (1) {\n'
   '\t\trtl8366_smi_read_reg(smi, 0x1f00, &data);\n'
   '\t\tif ((data & RTL8367B_IA_STATUS_PHY_BUSY) == 0)\n'
   '\t\t\tbreak;\n'
   '\n'
   '\t\tif (timeout--) {\n'
   '\t\t\tdev_err(smi->parent, "phy write timed out\\n");\n'
   '\t\t\treturn -ETIMEDOUT;\n'
   '\t\t}\n'
   '\t}\n'
   '\treturn 0;\n'
   '}\n\n'
   'MODULE_PARM_DESC(dir842_cpu_port_mask,\n'
   '\t\t "DIR-842: write 8367S regs 0x890-0x892 = 1<<cpu_port at probe, as stock does (1=on default, 0=leave the loader\'s 0x00ff).");\n\n'
   'static bool rtl8367b_is_8367s(struct rtl8366_smi *smi)\n'
   '{\n'
   '\tu32 chip_num = 0;\n\n'
   '\trtl8366_smi_write_reg(smi, RTL8367B_RTL_MAGIC_ID_REG,\n'
   '\t\t\t      RTL8367B_RTL_MAGIC_ID_VAL);\n'
   '\trtl8366_smi_read_reg(smi, RTL8367B_CHIP_NUMBER_REG, &chip_num);\n'
   '\treturn chip_num == 0x6367;\n'
   '}\n\n'
   'static int rtl8367b_reset_chip(struct rtl8366_smi *smi)\n'
   '{\n'
   '\t(void)smi; return 0;\n'
   '}\n\n'
   '/*\n'
   ' * smi singleton\n'
   ' */\n'
   'static struct rtl8366_smi *g_dir842_smi;\n\n'
   'int rtl8367s_cpu_tag_enable(void)\n'
   '{\n'
   '\tstruct rtl8366_smi *smi = g_dir842_smi;\n'
   '\tu32 v1301 = 0, v1219 = 0, v121a = 0;\n'
   '\tunsigned int cpuport;\n\n'
   '\tif (!smi)\n'
   '\t\treturn -ENODEV;\n\n'
   '\trtl8366_smi_read_reg(smi, 0x1301, &v1301);\n'
   '\tcpuport = (((v1301 >> 4) & 0xf) == 1) ? 5 : 6;\n'
   '\trtl8366_smi_write_reg(smi, 0x1219, 0x0040);\n'
   '\trtl8366_smi_write_reg(smi, 0x121a, 0x02b1);\n'
   '\trtl8366_smi_write_reg(smi, 0x121b, 0x00b5);\n'
   '\trtl8366_smi_write_reg(smi, 0x0890, 0x00ff);\n'
   '\trtl8366_smi_write_reg(smi, 0x0891, 0x00ff);\n'
   '\trtl8366_smi_write_reg(smi, 0x0892, 0x00ff);\n'
   '\trtl8366_smi_write_reg(smi, 0x0893, 0x00ff);\n\n'
   '\trtl8366_smi_read_reg(smi, 0x1219, &v1219);\n'
   '\trtl8366_smi_read_reg(smi, 0x121a, &v121a);\n'
   '\tprintk(KERN_ERR "DIR842 8367S cpu_tag ON: cpuPort=%u reg1301=%04x "\n'
   '\t       "reg1219=%04x reg121a=%04x\\n", cpuport, v1301, v1219, v121a);\n'
   '\treturn 0;\n'
   '}\n'
   'EXPORT_SYMBOL(rtl8367s_cpu_tag_enable);\n\n'
   'static int rtl8367b_setup(struct rtl8366_smi *smi)\n'
   '{\n'
   '\tint err = 0;\n'
   '\tg_dir842_smi = smi;\n'
   '\tif (rtl8367b_is_8367s(smi)) {\n'
   '\t\tu32 dr, dv, cpu_mask = 0;\n'
   '\t\tfor (dr = 0x1219; dr <= 0x121c; dr++) {\n'
   '\t\t\trtl8366_smi_read_reg(smi, dr, &dv);\n'
   '\t\t\tprintk(KERN_ERR "DIR842 8367Sdump[%04x]=%04x\\n", dr, dv);\n'
   '\t\t}\n'
   '\t\tfor (dr = 0x0890; dr <= 0x0893; dr++) {\n'
   '\t\t\trtl8366_smi_read_reg(smi, dr, &dv);\n'
   '\t\t\tprintk(KERN_ERR "DIR842 8367Sdump[%04x]=%04x\\n", dr, dv);\n'
   '\t\t}\n\n'
   '\t\t/* \u2605 STOCK PARITY, decoded from the stock kernel itself. At\n'
   '\t\t */\n'
   '\t\t(void)cpu_mask;\n'
   '\t}\n'
   '\tif (!rtl8367b_is_8367s(smi)) {\n'
   '\t\tif (0) {\n'
   '\t\t\t(void)smi;\n'
   '\t\t}\n'
   '\t}\n\n'
   '\t/* set maximum packet length to 1536 bytes */\n'
   '\tREG_RMW(smi, RTL8367B_SWC0_REG, RTL8367B_SWC0_MAX_LENGTH_MASK,\n'
   '\t\tRTL8367B_SWC0_MAX_LENGTH_1536);\n\n'
   '\t/*\n'
   '\t * discard VLAN tagged packets if the port is not a member of\n'
   '\t * the VLAN with which the packets is associated.\n'
   '\t */\n'
   '\tREG_WR(smi, RTL8367B_VLAN_INGRESS_REG, RTL8367B_PORTS_ALL);\n'
   '\treturn err;\n'
   '}\n\n'
   'static int rtl8367b_get_vlan_mc(struct rtl8366_smi *smi, u32 index,\n'
   '\t\t\t\tstruct rtl8366_vlan_mc *vlanmc)\n'
   '{\n'
   '\tassert(index < RTL8367B_NUM_VLANS);\n'
   '\t*vlanmc = smi->vlanmc[index];\n'
   '\treturn 0;\n'
   '}\n\n'
   'static int rtl8367b_set_vlan_4k(struct rtl8366_smi *smi,\n'
   '\t\t\t\tconst struct rtl8366_vlan_4k *vlan4k)\n'
   '{\n'
   '\tint err = 0;\n'
   '\tassert(vlan4k->vid < RTL8367B_NUM_VIDS);\n'
   '\tsmi->vlan4k_member[vlan4k->vid] = vlan4k->member;\n'
   '\tsmi->vlan4k_untag[vlan4k->vid] = vlan4k->untag;\n'
   '\tsmi->vlan4k_writes++;\n'
   '\t/* write table access control word */\n'
   '\tREG_WR(smi, RTL8367B_TA_CTRL_REG, RTL8367B_TA_CTRL_CVLAN_WRITE);\n'
   '\n'
   '\treturn 0;\n'
   '}\n\n'
   'static int rtl8367b_sw_get_max_length(struct switch_dev *dev,\n'
   '\t\t\t\t     const struct switch_attr *attr,\n'
   '\t\t\t\t     struct switch_val *val)\n'
   '{\n'
   '\tstruct rtl8366_smi *smi = sw_to_rtl8366_smi(dev);\n'
   '\tu32 data;\n'
   '\n'
   '\trtl8366_smi_read_reg(smi, RTL8367B_SWC0_REG, &data);\n'
   '\tval->value.i = (data & RTL8367B_SWC0_MAX_LENGTH_MASK) >>\n'
   '\t\t\tRTL8367B_SWC0_MAX_LENGTH_SHIFT;\n'
   '\n'
   '\treturn 0;\n'
   '}\n\n'
   'static int rtl8367b_sw_set_max_length(struct switch_dev *dev,\n'
   '\t\t\t\t     const struct switch_attr *attr,\n'
   '\t\t\t\t     struct switch_val *val)\n'
   '{\n'
   '\tstruct rtl8366_smi *smi = sw_to_rtl8366_smi(dev);\n'
   '\tu32 max_len;\n'
   '\n'
   '\tswitch (val->value.i) {\n'
   '\tcase 0:\n'
   '\t\tmax_len = RTL8367B_SWC0_MAX_LENGTH_1522;\n'
   '\t\tbreak;\n'
   '\tcase 1:\n'
   '\t\tmax_len = RTL8367B_SWC0_MAX_LENGTH_1536;\n'
   '\t\tbreak;\n'
   '\tcase 2:\n'
   '\t\tmax_len = RTL8367B_SWC0_MAX_LENGTH_1552;\n'
   '\t\tbreak;\n'
   '\tcase 3:\n'
   '\t\tmax_len = RTL8367B_SWC0_MAX_LENGTH_16000;\n'
   '\t\tbreak;\n'
   '\tdefault:\n'
   '\t\treturn -EINVAL;\n'
   '\t}\n'
   '\n'
   '\treturn rtl8366_smi_rmwr(smi, RTL8367B_SWC0_REG,\n'
   '\t\t\t        RTL8367B_SWC0_MAX_LENGTH_MASK, max_len);\n'
   '}\n\n'
   'static int rtl8367b_detect(struct rtl8366_smi *smi)\n'
   '{\n'
   '\tu32 chip_num = 0, chip_ver = 0;\n'
   '\tint ret;\n'
   '\tret = rtl8366_smi_read_reg(smi, RTL8367B_CHIP_NUMBER_REG, &chip_num);\n'
   '\tif (ret) {\n'
   '\t\tdev_err(smi->parent, "unable to read %s\\n",\n'
   '\t\t\t"chip number");\n'
   '\t\treturn ret;\n'
   '\t}\n'
   '\n'
   '\tret = rtl8366_smi_read_reg(smi, RTL8367B_CHIP_VER_REG, &chip_ver);\n'
   '\tif (ret) {\n'
   '\t\treturn ret;\n'
   '\t}\n'
   '\treturn 0;\n'
   '}\n\n'
   'static int rtl8367b_remove(struct platform_device *pdev)\n'
   '{\n'
   '\tstruct rtl8366_smi *smi = platform_get_drvdata(pdev);\n'
   '\n'
   '\tif (smi) {\n'
   '\t\trtl8367b_switch_cleanup(smi);\n'
   '\t\tplatform_set_drvdata(pdev, NULL);\n'
   '\t\trtl8366_smi_cleanup(smi);\n'
   '\t}\n'
   '\treturn 0;\n'
   '}\n'
  )
  sim_c=r"""#define _GNU_SOURCE
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
typedef uint8_t uint8; typedef uint16_t uint16; typedef uint32_t uint32;
typedef int32_t int32; typedef u16 __be16; typedef u32 dma_addr_t; typedef int netdev_tx_t; typedef int irqreturn_t;
#define __iomem
#define NETDEV_TX_OK 0
#define NETDEV_TX_BUSY 1
#define PCIBIOS_SUCCESSFUL 0
#define PCIBIOS_DEVICE_NOT_FOUND 0x86
#define PCIBIOS_BAD_REGISTER_NUMBER 0x87
#define PCI_SLOT(devfn) (((devfn) >> 3) & 0x1f)
#define PCI_FUNC(devfn) ((devfn) & 0x07)
#define PCI_COMMAND 0x04
#define PCI_COMMAND_IO 0x1
#define PCI_COMMAND_MEMORY 0x2
#define PCI_COMMAND_MASTER 0x4
#define PCI_EXP_DEVCTL_PAYLOAD 0x00e0
#define IS_ERR(p) ((uintptr_t)(p) >= (uintptr_t)-4095)
#define PTR_ERR(p) ((int)(intptr_t)(p))
#define EXPORT_SYMBOL(x)
#define BUILD_BUG_ON(c) _Static_assert(!(c), #c)
#define BIT(n) (1u << (n))
#define likely(x) (x)
#define unlikely(x) (x)
#define ETH_ALEN 6
#define ETH_HLEN 14
#define VLAN_ETH_HLEN 18
#define VLAN_VID_MASK 0x0fffu
#define ETH_P_8021Q 0x8100
struct vlan_ethhdr { u8 h_dest[6]; u8 h_source[6]; __be16 h_vlan_proto; __be16 h_vlan_TCI; __be16 h_vlan_encapsulated_proto; };
#define RTL819X_CLUSTER_SIZE 2048
#define RTL819X_WATCHDOG_INTERVAL 1
#define GFP_KERNEL 0
#define EINVAL 22
#define ENODEV 19
#define ETIMEDOUT 110
#define KERN_ERR "<3>"
#define DMA_FROM_DEVICE 2
#define DMA_TO_DEVICE 1
#define GDSR0_USEDDSC_MASK 0x0fff0000u
#define GDSR0_DSCRUNOUT (1u << 28)
#define REALTEK_SR_REG_ID 0x00u
#define REALTEK_SR_REG_BOOTSTRAP 0x08u
#define REALTEK_SR_CLKMANAGE 0x10u
#define REALTEK_SR_PCIE_PHY0 0x50u
#define REALTEK_SR_MDIORST 0x100u
#define REALTEK_SR_BS_40MHZ BIT(24)
#define RTL865X_VID_WAN 1
#define RTL865X_VID_LAN 2
#define GW_JACK_WAN 4
#define GW_JACK_LAN_MASK 0x0F
#define R_CPUIISR 0x02c
#define STATUSF_IP4 1
#define NIC_IIMR (RX_DONE_IE_ALL | TX_ALL_DONE_IE_ALL | PKTHDR_DESC_RUNOUT_IE_ALL)
#define RTL8367B_SWC0_REG 0x1200u
#define RTL8367B_SWC0_MAX_LENGTH_SHIFT 13
#define RTL8367B_SWC0_MAX_LENGTH_MASK 0x6000u
#define RTL8367B_SWC0_MAX_LENGTH_1522 0x0000u
#define RTL8367B_SWC0_MAX_LENGTH_1536 0x2000u
#define RTL8367B_SWC0_MAX_LENGTH_1552 0x4000u
#define RTL8367B_SWC0_MAX_LENGTH_16000 0x6000u
#define RTL8367B_VLAN_INGRESS_REG 0x07a8u
#define RTL8367B_PORTS_ALL 0x00ffu
#define RTL8367B_NUM_VLANS 32
#define RTL8367B_NUM_VIDS 4096
#define RTL8367B_IA_STATUS_PHY_BUSY BIT(0)
#define RTL8367B_RTL_MAGIC_ID_REG 0x13c2u
#define RTL8367B_RTL_MAGIC_ID_VAL 0x0249u
#define RTL8367B_CHIP_NUMBER_REG 0x1300u
#define RTL8367B_CHIP_VER_REG 0x1301u
#define RTL8367B_TA_CTRL_REG 0x0500u
#define RTL8367B_TA_CTRL_CVLAN_WRITE 0x0001u
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x, v) ((x) = (v))
static inline unsigned long __ffs(unsigned long word) { return (unsigned long)__builtin_ctzl(word); }
#define module_param(a, b, c)
#define MODULE_PARM_DESC(a, b)
#define wmb() do {} while (0)
#define rmb() do {} while (0)
#define local_irq_save(f) ((f) = 0)
#define local_irq_restore(f) ((void)(f))
static inline u16 htons_sim(u16 v) { return (u16)((v >> 8) | (v << 8)); }
#define htons(x) htons_sim(x)
#define ntohs(x) htons_sim(x)
static inline u16 get_unaligned_raw16(const __be16 *p) { u16 v; memcpy(&v, p, 2); return v; }
#define get_unaligned(p) get_unaligned_raw16(p)
static inline u16 get_unaligned_be16(const void *p) { const u8 *b = (const u8 *)p; return (u16)(((u16)b[0] << 8) | b[1]); }
static inline u32 get_unaligned_le32(const void *p) { u32 v; memcpy(&v, p, 4); return v; }
static inline u32 crc32_le(u32 c, const u8 *p, size_t n) { (void)p; (void)n; return c; }
static int g_dp_poll_logs, g_dp_pressure_logs, g_isr_logs, g_last_stall_hits;
static inline void sim_sink(const char *f, ...) { (void)f; }
#define printk(f, ...) sim_sink(f, ##__VA_ARGS__)
#define pr_debug(f, ...) sim_sink(f, ##__VA_ARGS__)
#define pr_info(f, ...) sim_sink(f, ##__VA_ARGS__)
#define pr_err(f, ...) do { sim_sink(f, ##__VA_ARGS__); if (strstr(f, "rtl819x DP: poll#")) g_dp_poll_logs++; } while (0)
#define pr_err_once(f, ...) sim_sink(f, ##__VA_ARGS__)
#define pr_err_ratelimited(f, ...) do { sim_sink(f, ##__VA_ARGS__); if (strstr(f, "PRESSURE")) g_dp_pressure_logs++; } while (0)
#define pr_info_ratelimited(f, ...) do { sim_sink(f, ##__VA_ARGS__); if (strstr(f, "rtl819x isr#")) g_isr_logs++; } while (0)
#define dev_info(d, f, ...) do { (void)(d); sim_sink(f, ##__VA_ARGS__); } while (0)
#define dev_warn(d, f, ...) do { (void)(d); sim_sink(f, ##__VA_ARGS__); } while (0)
#define dev_err(d, f, ...) do { (void)(d); sim_sink(f, ##__VA_ARGS__); } while (0)
struct device_node;
struct device { struct device_node *of_node; void *drvdata; };
struct platform_device { struct device dev; };
struct work_struct { int dummy; };
struct timer_list { int dummy; };
struct mutex { int dummy; };
static struct mutex rtl865x_hal_lock;
static unsigned long jiffies;
struct { u32 start; } iomem_resource;
struct pci_controller { void *mem_resource; };
struct realtek_pci_controller { u8 *rc_cfg_base; u8 *rc_ext_base; u8 *dev_cfg0_base; u8 *dev_cfg1_base; void *clk; int link_up; int bus_number; struct pci_controller pci_controller; int mem_res; };
struct pci_bus { unsigned char number; struct realtek_pci_controller *sysdata; };
struct net_device_stats { unsigned long rx_dropped; unsigned long rx_packets; unsigned long tx_dropped; unsigned long tx_packets; };
struct net_device { struct { struct device *parent; } dev; struct net_device_stats stats; bool stopped; bool running; };
struct napi_struct { int dummy; };
struct rtl819x_eth_priv { u8 *base; struct net_device *dev; struct napi_struct napi; struct work_struct hang_work; struct timer_list rx_timer; };
static struct rtl819x_eth_priv *g_eth_priv;
static int g_carrier_off_calls, g_carrier_on_calls, g_napi_enable_calls, g_wake_queue_calls, g_del_timer_calls, g_cancel_work_calls, g_init_work_calls;
static void rtl819x_fabric_full_reset(void) {}
static void rtl819x_rx_timer(struct timer_list *t) { (void)t; }
static void netif_carrier_off(struct net_device *d) { (void)d; g_carrier_off_calls++; }
static void netif_carrier_on(struct net_device *d) { (void)d; g_carrier_on_calls++; }
static void napi_enable(struct napi_struct *n) { (void)n; g_napi_enable_calls++; }
static void napi_disable(struct napi_struct *n) { (void)n; }
static void napi_schedule(struct napi_struct *n) { (void)n; }
static void mutex_unlock(struct mutex *m) { (void)m; }
static void netif_wake_queue(struct net_device *d) { d->stopped = false; g_wake_queue_calls++; }
static void netif_start_queue(struct net_device *d) { d->stopped = false; }
static void netif_stop_queue(struct net_device *d) { d->stopped = true; }
static bool netif_queue_stopped(const struct net_device *d) { return d->stopped; }
static bool netif_running(const struct net_device *d) { return d->running; }
static void INIT_WORK(struct work_struct *w, void (*fn)(struct work_struct *)) { (void)w; (void)fn; g_init_work_calls++; }
static void timer_setup(struct timer_list *t, void (*fn)(struct timer_list *), unsigned int f) { (void)t; (void)fn; (void)f; }
static void mod_timer(struct timer_list *t, unsigned long exp) { (void)t; (void)exp; }
static void del_timer_sync(struct timer_list *t) { (void)t; g_del_timer_calls++; }
static void cancel_work_sync(struct work_struct *w) { (void)w; g_cancel_work_calls++; }
static void *devm_clk_get(struct device *d, const char *id) { (void)d; (void)id; static int c; return &c; }
struct sk_buff { u8 buf[2048]; u8 *data; u32 len; u16 protocol; bool vlan_present; u16 vlan_tci; bool nonlinear; bool linearize_fail; };
struct rtl8366_vlan_4k { unsigned short vid; unsigned int member; unsigned int untag; unsigned char fid; };
struct rtl8366_vlan_mc { unsigned short vid; unsigned int member; unsigned int untag; unsigned char fid; };
struct rtl8366_smi { struct device *parent; u16 regs[0x2000]; int phy_busy_polls; struct rtl8366_vlan_mc vlanmc[RTL8367B_NUM_VLANS]; unsigned int vlan4k_member[RTL8367B_NUM_VIDS]; unsigned int vlan4k_untag[RTL8367B_NUM_VIDS]; int vlan4k_writes; };
struct switch_dev { struct rtl8366_smi *smi; };
struct switch_attr { int dummy; };
struct switch_val { union { int i; } value; };
static struct rtl8366_smi *sw_to_rtl8366_smi(struct switch_dev *d) { return d->smi; }
static int rtl8366_smi_read_reg(struct rtl8366_smi *s, u32 addr, u32 *val) {
    assert(addr < 0x2000u);
    if (addr == 0x1f00u && s->phy_busy_polls > 0) { s->phy_busy_polls--; *val = RTL8367B_IA_STATUS_PHY_BUSY; return 0; }
    *val = s->regs[addr]; return 0;
}
static int rtl8366_smi_write_reg(struct rtl8366_smi *s, u32 addr, u32 val) { assert(addr < 0x2000u); s->regs[addr] = (u16)val; return 0; }
static int rtl8366_smi_rmwr(struct rtl8366_smi *s, u32 addr, u32 mask, u32 data) { assert(addr < 0x2000u); s->regs[addr] = (u16)((s->regs[addr] & ~mask) | (data & mask)); return 0; }
static void rtl8367b_switch_cleanup(struct rtl8366_smi *s) { (void)s; }
static void rtl8366_smi_cleanup(struct rtl8366_smi *s) { (void)s; }
#define REG_WR(_s, _r, _v) do { err = rtl8366_smi_write_reg(_s, _r, _v); if (err) return err; } while (0)
#define REG_RMW(_s, _r, _m, _v) do { err = rtl8366_smi_rmwr(_s, _r, _m, _v); if (err) return err; } while (0)
static struct device g_dmadev;
static struct net_device g_ndev_obj = { .dev = { .parent = &g_dmadev }, .running = true };
static struct net_device *g_ndev = &g_ndev_obj;
static struct net_device *dev = &g_ndev_obj;
static int g_alloc_skbs, g_free_skbs, g_linearize_calls, g_eth_pad_calls, g_dma_sync_calls;
static bool g_fail_rx_skb_alloc;
static u16 g_last_rx_vid;
static struct sk_buff *netdev_alloc_skb(struct net_device *d, u32 sz) {
    (void)d; (void)sz;
    if (g_fail_rx_skb_alloc) return NULL;
    struct sk_buff *s = mmap(NULL, sizeof(*s), PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS|MAP_32BIT, -1, 0);
    assert(s != MAP_FAILED && ((uintptr_t)s >> 32) == 0);
    s->data = s->buf; g_alloc_skbs++; return s;
}
static void dev_kfree_skb_any(struct sk_buff *s) { assert(s); g_free_skbs++; munmap(s, sizeof(*s)); }
static bool skb_is_nonlinear(const struct sk_buff *s) { return s->nonlinear; }
static int skb_linearize(struct sk_buff *s) { g_linearize_calls++; if (s->linearize_fail) return -1; s->nonlinear = false; return 0; }
static int eth_skb_pad(struct sk_buff *s) {
    g_eth_pad_calls++;
    if (s->len < 60) {
        memset(s->data + s->len, 0, 60 - s->len);
        s->len = 60;
    }
    return 0;
}
static void *kcalloc(size_t n, size_t sz, int gfp) { (void)gfp; return calloc(n, sz); }
static void kfree(void *p) { free(p); }
static u32 g_next_phys = 0x03e00000u;
static bool g_fail_dma_alloc;
static void *dma_alloc_coherent(struct device *d, size_t sz, dma_addr_t *phys, int gfp) {
    (void)d; (void)gfp;
    if (g_fail_dma_alloc) return NULL;
    void *p = calloc(1, sz); assert(p);
    *phys = g_next_phys; g_next_phys += (u32)((sz + 0xfffu) & ~0xfffu); return p;
}
static void dma_free_coherent(struct device *d, size_t sz, void *v, dma_addr_t phys) { (void)d; (void)sz; (void)phys; free(v); }
static u32 g_dma_cnt;
static dma_addr_t dma_map_single(struct device *d, void *ptr, size_t sz, int dir) { (void)d; (void)ptr; (void)sz; (void)dir; return 0x02000000u + (++g_dma_cnt) * 0x1000u; }
static int dma_mapping_error(struct device *d, dma_addr_t a) { (void)d; (void)a; return 0; }
static void dma_unmap_single(struct device *d, dma_addr_t a, size_t sz, int dir) { (void)d; (void)a; (void)sz; (void)dir; }
static void dma_sync_single_for_device(struct device *d, dma_addr_t a, size_t sz, int dir) { (void)d; (void)a; (void)sz; (void)dir; g_dma_sync_calls++; }
static u32 g_soc_id, g_bootstrap = REALTEK_SR_BS_40MHZ, g_clkmanage, g_pcie_phy0, g_mdiorst;
static u32 g_pad, g_maccr, g_maccr1, g_pitcr, g_pcrp0, g_p0gmiicr, g_extpcr0, g_macctrl1, g_mscr, g_sirr, g_gimr, g_sbfcr0, g_gdsr0, g_gdsr_cong;
static u32 g_pbfcr[6], g_qpktfcr_p0[3], g_qpktfcr_p6[3], g_cpuif[0x40];
static u32 g_rc_cfg[0x200], g_rc_ext[0x10], g_dev_cfg0[0x100], g_dev_cfg1[0x100];
static bool g_sticky_runout;
static int g_is_rsd0614, fabric_gw_rearm = 1, g_mdio_08_writes, g_reset_calls, g_pcie_succeed_on_attempt;
static u32 g_mdio_08_val;
static int g_seq_pwrcr_low_before_perst_low, g_seq_pwrcr_high_before_perst_high;
static void mdelay(unsigned long ms) {
    if (ms == 290) {
        assert(g_rc_ext[0x8 >> 2] == 0x01u && (g_pcie_phy0 & BIT(1)) == 0u);
        g_seq_pwrcr_low_before_perst_low++;
    } else if (ms == 10 && g_rc_ext[0x8 >> 2] == 0x81u && (g_pcie_phy0 & BIT(1)) == 0u) {
        g_seq_pwrcr_high_before_perst_high++;
    }
}
static void udelay(unsigned long us) { (void)us; }
static unsigned long clk_get_rate(void *c) { (void)c; return 40000000UL; }
static u32 sr_r32(u32 reg) {
    if (reg == REALTEK_SR_REG_ID) return g_soc_id;
    if (reg == REALTEK_SR_REG_BOOTSTRAP) return g_bootstrap;
    if (reg == REALTEK_SR_CLKMANAGE) return g_clkmanage;
    if (reg == REALTEK_SR_PCIE_PHY0) return g_pcie_phy0;
    if (reg == REALTEK_SR_MDIORST) return g_mdiorst;
    assert(!"unexpected sr_r32"); return 0;
}
static void sr_w32(u32 val, u32 reg) {
    if (reg == REALTEK_SR_CLKMANAGE) g_clkmanage = val;
    else if (reg == REALTEK_SR_PCIE_PHY0) {
        if (!(g_pcie_phy0 & BIT(1)) && (val & BIT(1))) {
            g_reset_calls++;
            g_rc_cfg[0x728 >> 2] = (g_pcie_succeed_on_attempt > 0 && g_reset_calls >= g_pcie_succeed_on_attempt) ? 0x030e9d11u : 0x0c454504u;
        }
        g_pcie_phy0 = val;
    } else if (reg == REALTEK_SR_MDIORST) g_mdiorst = val;
    else assert(!"unexpected sr_w32");
}
static u32 __raw_readl(const void *p) { return *(const volatile u32 *)p; }
static void __raw_writel(u32 v, void *p) { *(volatile u32 *)p = v; }
static u8 __raw_readb(const void *p) { return *(const volatile u8 *)p; }
static void __raw_writeb(u8 v, void *p) { *(volatile u8 *)p = v; }
static void __raw_writew(u16 v, void *p) { *(volatile u16 *)p = v; }
static inline void realtek_pcie_mdio_write(struct realtek_pci_controller *rpc, u32 reg, u32 val) { (void)rpc; if (reg == 0x08u) { g_mdio_08_writes++; g_mdio_08_val = val; } }
static inline volatile u32 *reg_slot(u32 addr) {
    if (addr == 0xB8000000u) return &g_soc_id;
    if (addr == 0xB8000850u) return &g_pad;
    if (addr == 0xB8003000u) return &g_gimr;
    if (addr >= 0xB8010000u && addr < 0xB8010100u) {
        if (addr == 0xB801002Cu && g_sticky_runout) g_cpuif[0x2Cu >> 2] = (1u << 17);
        return &g_cpuif[(addr - 0xB8010000u) >> 2];
    }
    if (addr == 0xBB804000u) return &g_maccr;
    if (addr == 0xBB804058u) return &g_maccr1;
    if (addr == 0xBB804100u) return &g_pitcr;
    if (addr == 0xBB804104u) return &g_pcrp0;
    if (addr == 0xBB80414Cu) return &g_p0gmiicr;
    if (addr == 0xBB804204u) return &g_sirr;
    if (addr == 0xBB804410u) return &g_mscr;
    if (addr == 0xBB804500u) return &g_sbfcr0;
    if (addr >= 0xBB80450Cu && addr <= 0xBB804520u) return &g_pbfcr[(addr - 0xBB80450Cu) >> 2];
    if (addr >= 0xBB80457Cu && addr <= 0xBB804584u) return &g_qpktfcr_p0[(addr - 0xBB80457Cu) >> 2];
    if (addr >= 0xBB8045C4u && addr <= 0xBB8045CCu) return &g_qpktfcr_p6[(addr - 0xBB8045C4u) >> 2];
    if (addr == 0xBB805100u) return &g_macctrl1;
    if (addr == 0xBB805108u) return &g_extpcr0;
    if (addr == 0xBB806100u) return &g_gdsr0;
    if (addr == 0xBB806104u) return &g_gdsr_cong;
    assert(!"unexpected REG32 addr"); return &g_mscr;
}
#define REG32(addr) (*reg_slot(addr))
static u32 readl(const void *p) { (void)p; return 0; }
static int rtl8367s_trunk_pause_set(int on) { (void)on; return 0; }
static bool of_machine_is_compatible(const char *s) { return g_is_rsd0614 && strcmp(s, "rockspace,rsd0614") == 0; }
static void eth_hw_addr_random(void *d) { (void)d; }
static void platform_set_drvdata(struct platform_device *p, void *d) { p->dev.drvdata = d; }
static void *platform_get_drvdata(struct platform_device *p) { return p->dev.drvdata; }
static struct sk_buff *skb_vlan_untag(struct sk_buff *s) { return s; }
static void __vlan_hwaccel_put_tag(struct sk_buff *s, u16 proto, u16 vid) { (void)s; (void)proto; g_last_rx_vid = vid; }
static void napi_gro_receive(struct napi_struct *n, struct sk_buff *s) { (void)n; dev_kfree_skb_any(s); }
static bool napi_complete_done(struct napi_struct *n, int d) { (void)n; (void)d; return true; }
static void set_c0_status(int v) { (void)v; }
static bool skb_vlan_tag_present(struct sk_buff *s) { return s->vlan_present; }
static u16 skb_vlan_tag_get(struct sk_buff *s) { return s->vlan_tci; }
#include "arch/mips/pci/pci-realtek.c"
#include "drivers/net/phy/rtl8367b.c"
#include "drivers/net/ethernet/rtl819x/rtl819x_swnic.c"
#include "drivers/net/ethernet/rtl819x/rtl819x-eth.c"
int main(void) {
    struct realtek_pci_controller rpc = {
        .rc_cfg_base = (u8 *)g_rc_cfg, .rc_ext_base = (u8 *)g_rc_ext,
        .dev_cfg0_base = (u8 *)g_dev_cfg0, .dev_cfg1_base = (u8 *)g_dev_cfg1,
        .bus_number = 0,
    };
    struct pci_bus bus1 = { .number = 1, .sysdata = &rpc };
    struct platform_device pdev = { 0 };
    struct napi_struct napi = { 0 };
    struct rtl819x_eth_priv epriv = { .base = (u8 *)g_cpuif, .dev = g_ndev };
    struct rtl8366_smi smi = { .parent = &g_dmadev };
    struct switch_dev swdev = { .smi = &smi };
    struct switch_val swval = { 0 };
    struct work_struct w = { 0 };
    uint32 rxc[NEW_NIC_MAX_RX_DESC_RING] = { 16, 0, 0, 0, 0, 0 };
    uint32 txc[NEW_NIC_MAX_TX_DESC_RING] = { 16, 0, 0, 0 };
    g_eth_priv = &epriv;

    /* 0a. K1: PCIe raw_write ~(mask << s) preserves lower/upper bytes & rejects PCI_FUNC != 0 */
    g_dev_cfg0[0] = 0x11223344u;
    assert(realtek_pci_raw_write((u8 *)g_dev_cfg0, 1, 1, 0x1aa) == PCIBIOS_SUCCESSFUL);
    assert(g_dev_cfg0[0] == 0x1122aa44u);
    assert(realtek_pci_raw_write((u8 *)g_dev_cfg0, 2, 2, 0xbeefu) == PCIBIOS_SUCCESSFUL);
    assert(g_dev_cfg0[0] == 0xbeefaa44u);
    u32 pci_v = 0;
    assert(realtek_pci_read(&bus1, 1, 0, 4, &pci_v) == PCIBIOS_DEVICE_NOT_FOUND);
    assert(realtek_pci_write(&bus1, 1, 0, 4, 0) == PCIBIOS_DEVICE_NOT_FOUND);

    /* 0b. K10/K11: RTL8367S PHY poll !timeout--, 1552B max-frame, stale 4K CVLAN 0..31 + MC vid>=32 cleanup, remove cache reset */
    smi.regs[RTL8367B_CHIP_NUMBER_REG] = 0x6367u;
    smi.regs[0x088c] = 0x05f2u;
    smi.phy_busy_polls = 2;
    u32 phy_v = 0;
    assert(rtl8367b_read_phy_reg(&smi, 0, 0, &phy_v) == 0);
    smi.phy_busy_polls = 2;
    assert(rtl8367b_write_phy_reg(&smi, 0, 0, 0x1234) == 0);
    smi.phy_busy_polls = 5;
    assert(rtl8367b_read_phy_reg(&smi, 0, 0, &phy_v) == -ETIMEDOUT);
    smi.phy_busy_polls = 0;
    for (int vid = 3; vid <= 8; vid++) { smi.vlan4k_member[vid] = 0x00ffu; smi.vlan4k_untag[vid] = 0x00ffu; }
    smi.vlanmc[5].vid = 100; smi.vlan4k_member[100] = 0x00ffu; smi.vlan4k_untag[100] = 0x00ffu;
    assert(rtl8367b_detect(&smi) == 0);
    assert(rtl8367b_setup(&smi) == 0);
    assert((smi.regs[0x1200] & 0x6000u) == 0x6000u && (smi.regs[0x0884] & 0x0003u) == 0x0003u);
    assert(smi.regs[0x088c] == 0x0610u && smi.regs[0x088d] == 0x0610u && smi.regs[0x088c] >= 1526u);
    assert(smi.vlan4k_writes == RTL8367B_NUM_VLANS + 1);
    for (int vid = 0; vid < RTL8367B_NUM_VLANS; vid++)
        assert(smi.vlan4k_member[vid] == 0u && smi.vlan4k_untag[vid] == 0u);
    assert(smi.vlan4k_member[100] == 0u && smi.vlan4k_untag[100] == 0u);
    assert(rtl8367b_sw_get_max_length(&swdev, NULL, &swval) == 0 && swval.value.i == 2);
    swval.value.i = 1;
    assert(rtl8367b_sw_set_max_length(&swdev, NULL, &swval) == 0 && smi.regs[0x088c] == 1536u);
    assert(rtl8367s_cpu_tag_enable() == 0);
    assert(smi.regs[0x121a] == 0x02b1u && smi.regs[0x088c] == 0x0610u);
    /* K17: Tagged-only 4K CVLAN VID=35 (NOT in MC table!) is tracked dirty and scrubbed by rtl8367b_setup()! */
    struct rtl8366_vlan_4k v35 = { .vid = 35, .member = 0x50u, .untag = 0u, .fid = 0 };
    assert(rtl8367b_set_vlan_4k(&smi, &v35) == 0);
    assert(smi.vlan4k_member[35] == 0x50u && rtl8367s_vlan_jack_mask(35) == 0x10u);
    assert(rtl8367b_setup(&smi) == 0);
    assert(smi.vlan4k_member[35] == 0u && rtl8367s_vlan_jack_mask(35) == 0u);
    platform_set_drvdata(&pdev, &smi);
    assert(rtl8367b_remove(&pdev) == 0 && g_dir842_smi == NULL && !g_rtl8367s_known);
    /* Non-8367S switch keeps legacy 0x2000 (1536B) and does not call rtl8367s_clear_stale_vlans */
    struct rtl8366_smi smi_leg = { .parent = &g_dmadev };
    smi_leg.regs[RTL8367B_CHIP_NUMBER_REG] = 0x6366u;
    assert(rtl8367b_setup(&smi_leg) == 0 && (smi_leg.regs[0x1200] & 0x6000u) == 0x2000u && smi_leg.vlan4k_writes == 0);

    /* 1. RTL8197FH-VG (0x81970001) PCIe0 retry recovers from 0x0c454504 on attempt 2 */
    g_soc_id = 0x81970001u; g_pad = 0x579fff7fu; g_maccr = 0x804a17f5u; g_pitcr = 0x00000001u; g_extpcr0 = 0x000c0000u; g_p0gmiicr = 0x00037d57u;
    g_macctrl1 = 0u; REG32(CPUICR1) = 0x00186183u;
    memset(g_qpktfcr_p0, 0, sizeof(g_qpktfcr_p0)); memset(g_qpktfcr_p6, 0, sizeof(g_qpktfcr_p6));
    g_is_rsd0614 = 1; fabric_gw_rearm = 1; g_mdio_08_writes = 0; p0_rx_delay = -1; p0_tx_delay = -1; desc_mode = -1;
    g_reset_calls = 0; g_pcie_succeed_on_attempt = 2; g_clkmanage = BIT(14);
    assert(realtek_pci_probe_link(&pdev, &rpc, 0) == 1);
    assert(rpc.link_up == 1 && g_reset_calls == 2 && g_mdio_08_writes == 2 && g_mdio_08_val == 0x3101u);
    assert(g_seq_pwrcr_low_before_perst_low == 2 && g_seq_pwrcr_high_before_perst_high >= 2);
    /* 1a. Bounded 3-attempt failure gates off CLKMANAGE BIT(14) cleanly */
    g_reset_calls = 0; g_pcie_succeed_on_attempt = 0;
    assert(realtek_pci_probe_link(&pdev, &rpc, 0) == 0);
    assert(rpc.link_up == 0 && g_reset_calls == 3 && (g_clkmanage & BIT(14)) == 0u);
    g_init_work_calls = 0; g_carrier_on_calls = 0; g_del_timer_calls = 0; g_cancel_work_calls = 0;
    assert(rtl819x_eth_probe(&pdev) == 0 && fabric_gw_rearm == 0 && g_init_work_calls == 1);
    assert(rtl819x_eth_open(g_ndev) == 0 && g_carrier_on_calls == 1 && g_init_work_calls == 1);
    assert(rtl819x_eth_close(g_ndev) == 0 && g_del_timer_calls == 2 && g_cancel_work_calls == 1);
    assert(rtl819x_use_new_desc() == true);
    assert(New_swNic_init(rxc, txc, 2048) == SUCCESS);
    rtl865x_start();
    assert(g_pad == 0x579fff7fu && g_maccr == 0x804a1485u && ((g_extpcr0 >> 16) & 0xFu) == 0x8u && ((g_pitcr >> 12) & 0x3Fu) == 0x1u);
    for (int qi = 0; qi < 3; qi++) assert(g_qpktfcr_p0[qi] == 0x00fc00ffu && g_qpktfcr_p6[qi] == 0x00fc00ffu);
    assert((g_p0gmiicr & 0x1Fu) == ((1u << 4) | 7u) && (g_p0gmiicr & (3u << 25)) == (3u << 25));
    assert(REG32(CPUICR1) == 0x001861d3u && REG32(DMA_CR1) == 15u * 24u && REG32(DMA_CR4) == TX_RING0_TAIL_AWARE);
    assert((REG32(TXRINGCR) & TX_RING0_EN) == TX_RING0_EN && REG32(CPUQDM0) == 0u && REG32(CPURMDCR0) == 0u);
    assert((g_macctrl1 & CF_CMAC_CLK_SEL) == CF_CMAC_CLK_SEL);
    /* 1b. New-desc RX + untagged WAN fallback VID + runt (<18B) drop + RX OOM cluster recycle */
    assert(rtl819x_new_desc_active() == true);
    NEWRX(0)->opts2 = 64u; NEWRX(0)->opts4 = (4u << 13) | (0u << 16); NEWRX(0)->opts1 = (2048u << 16);
    assert(New_swNic_rxPending() == 1);
    assert(rtl819x_eth_poll(&napi, 64) == 1 && g_last_rx_vid == RTL865X_VID_WAN);
    assert(NEWRX(0)->opts1 == ((2048u << 16) | DESC_SWCORE_OWNED));
    NEWRX(1)->opts2 = 17u; NEWRX(1)->opts4 = (4u << 13) | (0u << 16); NEWRX(1)->opts1 = (2048u << 16);
    assert(rtl819x_eth_poll(&napi, 64) == 0);
    assert(NEWRX(1)->opts1 == ((2048u << 16) | DESC_SWCORE_OWNED));
    /* K4: RX OOM recycles mapped buffer & advances rxCurr instead of livelocking */
    g_fail_rx_skb_alloc = true; g_dma_sync_calls = 0; unsigned long prev_drop = g_ndev->stats.rx_dropped;
    NEWRX(2)->opts2 = 64u; NEWRX(2)->opts4 = (4u << 13) | (0u << 16); NEWRX(2)->opts1 = (2048u << 16);
    assert(rtl819x_eth_poll(&napi, 64) == 0);
    assert(g_dma_sync_calls == 1 && g_ndev->stats.rx_dropped == prev_drop + 1 && rxCurr == 3u && (NEWRX(2)->opts1 & DESC_SWCORE_OWNED));
    g_fail_rx_skb_alloc = false;
    /* 1c. Persistent runout ISR storm guard when rx_done == 0 */
    g_sticky_runout = true;
    assert(rtl819x_eth_poll(&napi, 64) == 0);
    assert((REG32(CPUIIMR) & (PKTHDR_DESC_RUNOUT_IE_ALL | MBUF_DESC_RUNOUT_IE_ALL)) == 0u);
    g_sticky_runout = false;
    /* 1c2. USEDDSC=345 produces ZERO false PRESSURE/RX-STALL; USEDDSC=401 triggers both */
    dp_heartbeat = 0; g_dp_poll_logs = 0; g_dp_pressure_logs = 0; g_isr_logs = 0; g_gdsr0 = (345u << 16);
    for (int k = 0; k < 2500; k++) rtl819x_eth_isr(4, &epriv);
    assert(g_isr_logs == 1);
    for (int k = 0; k < 2500; k++) rtl819x_eth_poll(&napi, 64);
    assert(g_dp_poll_logs == 1 && g_dp_pressure_logs == 0);
    for (int k = 0; k < 512; k++) rtl819x_hang_check(&epriv);
    assert(g_last_stall_hits == 0);
    g_gdsr0 = (401u << 16);
    rtl819x_eth_poll(&napi, 64);
    assert(g_dp_pressure_logs == 1);
    for (int k = 0; k < 256; k++) rtl819x_hang_check(&epriv);
    assert(g_last_stall_hits == 1);
    g_gdsr0 = 0;
    /* 1d. New-desc TX: preserves BUSBURST_128WORDS, linearizes SKB, double-VLAN vs inline-only VLAN, K20 live WAN VID=35 jack mask, New_swNic_txFree */
    assert((REG32(CPUICR) & BUSBURST_128WORDS) == BUSBURST_128WORDS);
    assert(New_swNic_txFree() == 15);
    struct sk_buff *s0 = netdev_alloc_skb(g_ndev, 64); s0->len = 42; s0->vlan_present = true; s0->vlan_tci = 2; s0->nonlinear = true;
    g_linearize_calls = 0;
    assert(rtl819x_eth_xmit(s0, g_ndev) == 0);
    assert(g_linearize_calls == 1 && !s0->nonlinear && New_swNic_txFree() == 14);
    assert((REG32(CPUICR) & BUSBURST_128WORDS) == BUSBURST_128WORDS && (REG32(CPUICR) & TXFD) == TXFD);
    assert(NEWTX(0)->opts2 == ((64u << 15) | 0x3fu) && NEWTX(0)->opts3 == 2u && NEWTX(0)->opts4 == (0x0Fu << 24) && NEWTX(0)->opts5 == 0u);
    /* K6: Double-tagged (hwaccel outer + inline inner 0x8100) must still ask HW to insert outer tag (vtag=0x3f, tx_vi=0)! */
    struct sk_buff *s1 = netdev_alloc_skb(g_ndev, 128); s1->len = 100; s1->vlan_present = true; s1->vlan_tci = 1; s1->data[12] = 0x81; s1->data[13] = 0x00;
    assert(rtl819x_eth_xmit(s1, g_ndev) == 0);
    assert(NEWTX(1)->opts2 == ((104u << 15) | 0x3fu) && NEWTX(1)->opts3 == 1u && NEWTX(1)->opts4 == (0x10u << 24) && !(NEWTX(1)->opts1 & (1u << 28)));
    /* K6+K20: Inline-only 802.1Q on odd-aligned skb->data with ISP WAN VID=35 routes to WAN jack 4 (0x10), NOT LAN (0x0F)! */
    assert(rtl8367b_set_vlan_4k(&smi, &v35) == 0);
    struct sk_buff *s2 = netdev_alloc_skb(g_ndev, 128); s2->data = s2->buf + 1; s2->len = 100; s2->vlan_present = false; s2->data[12] = 0x81; s2->data[13] = 0x00; s2->data[14] = 0x00; s2->data[15] = 35;
    assert(rtl819x_eth_xmit(s2, g_ndev) == 0);
    assert(NEWTX(2)->opts2 == (104u << 15) && NEWTX(2)->opts3 == 35u && NEWTX(2)->opts4 == (0x10u << 24) && (NEWTX(2)->opts1 & (1u << 28)));
    assert(txMb.orig == NULL && New_swNic_txFree() == 12);
    NEWTX(0)->opts1 &= ~DESC_OWNED_BIT; NEWTX(1)->opts1 &= ~DESC_OWNED_BIT; NEWTX(2)->opts1 &= ~DESC_OWNED_BIT;
    New_swNic_txDone(0);
    assert(txDoneIdx == 3 && New_swNic_txFree() == 15 && tx_ri[0].skb == 0 && tx_ri[1].skb == 0 && tx_ri[2].skb == 0);
    /* Re-init with an in-flight TX SKB must cleanly free it without leaking */
    struct sk_buff *s_inflight = netdev_alloc_skb(g_ndev, 64); s_inflight->len = 60;
    assert(rtl819x_eth_xmit(s_inflight, g_ndev) == 0);
    assert(New_swNic_init(rxc, txc, 2048) == SUCCESS);
    /* 1e. Live A/B fallback desc_mode=0 on VG -> legacy 2-level CPUICR1=0x00000082 */
    desc_mode = 0;
    assert(New_swNic_init(rxc, txc, 2048) == SUCCESS);
    rtl865x_start();
    assert(rtl819x_new_desc_active() == false && new_desc_active == false && REG32(CPUICR1) == 0x00000082u && REG32(DMA_CR4) == 0u && REG32(CPURMDCR0) == (u32)rxMring.phys);
    struct sk_buff *s_leg = netdev_alloc_skb(g_ndev, 64); s_leg->len = 60;
    assert(rtl819x_eth_xmit(s_leg, g_ndev) == 0 && (REG32(CPUICR) & BUSBURST_128WORDS) == BUSBURST_128WORDS);
    TXR()[0] &= ~DESC_OWNED_BIT;
    New_swNic_txDone(0);
    struct sk_buff *s_leg_inflight = netdev_alloc_skb(g_ndev, 64); s_leg_inflight->len = 60;
    assert(rtl819x_eth_xmit(s_leg_inflight, g_ndev) == 0);
    assert(New_swNic_init(rxc, txc, 2048) == SUCCESS);
    New_swNic_freeRings();
    /* 1f. After freeRings() (or hang-work OOM), rxCnt/txCnt==0 and all RX/TX paths fail safely */
    assert(rxCnt == 0 && txCnt == 0 && New_swNic_rxPending() == 0 && New_swNic_txDone(0) == 0 && New_swNic_txFree() == 0);
    g_fail_dma_alloc = true; g_carrier_off_calls = 0; g_napi_enable_calls = 0; g_wake_queue_calls = 0;
    rtl819x_hang_work(&w);
    assert(g_carrier_off_calls == 1 && g_napi_enable_calls == 1 && g_wake_queue_calls == 0);
    assert(rxCnt == 0 && txCnt == 0 && New_swNic_rxPending() == 0 && New_swNic_txDone(0) == 0);
    g_fail_dma_alloc = false;
    /* 2. Non-VG RTL8197F (0x8197F001): auto legacy mode, 0xDA600000, RX_delay=5, no PITCR bit12, no PCIe MDIO 0x08, QPKTFCR untouched */
    g_soc_id = 0x8197F001u; g_pad = 0u; g_pitcr = 1u; g_extpcr0 = 0u; g_p0gmiicr = 0u;
    memset(g_qpktfcr_p0, 0, sizeof(g_qpktfcr_p0)); memset(g_qpktfcr_p6, 0, sizeof(g_qpktfcr_p6));
    g_is_rsd0614 = 0; fabric_gw_rearm = 1; g_mdio_08_writes = 0; p0_rx_delay = -1; p0_tx_delay = -1; desc_mode = -1;
    realtek_pcie_reset(&rpc);
    assert(g_mdio_08_writes == 0 && rtl819x_use_new_desc() == false);
    assert(rtl819x_eth_probe(&pdev) == 0 && fabric_gw_rearm == 1);
    assert(New_swNic_init(rxc, txc, 2048) == SUCCESS);
    rtl865x_start();
    assert(g_pad == 0xDA600000u && ((g_pitcr >> 12) & 0x3Fu) == 0u && (g_p0gmiicr & 0x1Fu) == ((1u << 4) | 5u));
    for (int qi = 0; qi < 3; qi++) assert(g_qpktfcr_p0[qi] == 0u && g_qpktfcr_p6[qi] == 0u);
    New_swNic_freeRings();
    assert(g_alloc_skbs == g_free_skbs);
    return 0;
}
"""
  with tempfile.TemporaryDirectory() as td:
   root=Path(td)
   for rel,body in (
    ('arch/mips/pci/pci-realtek.c',pci_fixture),
    ('arch/mips/realtek/irq.c',irq_fixture),
    ('drivers/net/phy/rtl8367b.c',rtl8367b_fixture),
    ('drivers/net/ethernet/rtl819x/rtl819x_regs.h',regs_fixture),
    ('drivers/net/ethernet/rtl819x/rtl819x_swnic.h',swnic_h_fixture),
    ('drivers/net/ethernet/rtl819x/rtl819x_swnic.c',swnic_c_fixture),
    ('drivers/net/ethernet/rtl819x/rtl819x-eth.c',eth_fixture),
    ('drivers/spi/spi-sheipa.c',sheipa_fixture),
   ):
    p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(body)
   r=subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(ROOT/'patches'/hs.VG_RGMII_PCIE_PATCH_NAME)],cwd=td,text=True,capture_output=True)
   self.assertEqual(r.returncode,0,r.stdout+r.stderr)
   irq_p=(root/'arch/mips/realtek/irq.c').read_text()
   self.assertNotIn('ic_w32(mips_chip_irqs',irq_p)
   self.assertIn('pending &= ~mips_chip_irqs;',irq_p)
   swnic_p=(root/'drivers/net/ethernet/rtl819x/rtl819x_swnic.c').read_text()
   # K19: verify txDoneIdx advances and tx_ri[txDoneIdx].skb clears BEFORE SMP_UNLOCK_ETH_XMIT in New_swNic_txDone()
   m_td=re.search(r'int32 New_swNic_txDone\(.*?\n\}\n',swnic_p,re.S)
   self.assertIsNotNone(m_td)
   td_body=m_td.group(0)
   self.assertLess(td_body.index('tx_ri[txDoneIdx].skb = 0;'),td_body.index('SMP_UNLOCK_ETH_XMIT(flags);'))
   self.assertLess(td_body.index('txDoneIdx = NEXT_IDX(txDoneIdx, txCnt);'),td_body.index('SMP_UNLOCK_ETH_XMIT(flags);'))
   sh_p=(root/'drivers/spi/spi-sheipa.c').read_text()
   for tok in ('DEFINE_MUTEX(sheipa_xfer_lock);','sheipa_xfer_err = -EIO;','if (sheipa_xfer_err)','data = 0xffffffffU;','memcpy(buf, &data, cnt);','if (len == 0)','cond_resched();','mutex_lock(&sheipa_xfer_lock);','msg->status = sheipa_xfer_err;','if (auto_mem == NULL)','if (!IS_ERR_OR_NULL(clk))','while (t > 0 && !sheipa_xfer_err)','if (tmp > 0 && !sheipa_xfer_err)'):
    self.assertIn(tok,sh_p)
   self.assertGreaterEqual(sh_p.count('sheipa_xfer_err = -EIO;'),3)
   self.assertNotIn('spin_lock_irqsave(&master->bus_lock_spinlock',sh_p)
   self.assertNotIn('spi_unregister_master(spi->master);',sh_p)
   (root/'sim_vg.c').write_text(sim_c)
   cc=subprocess.run(['gcc','-std=gnu11','-O2','-Wall','-Wextra','-Wno-unused-function','-Wno-unused-parameter','-Werror','-I',str(root),str(root/'sim_vg.c'),'-o',str(root/'sim_vg')],capture_output=True,text=True)
   self.assertEqual(cc.returncode,0,cc.stdout+cc.stderr)
   ex=subprocess.run([str(root/'sim_vg')],capture_output=True,text=True)
   self.assertEqual(ex.returncode,0,ex.stdout+ex.stderr)
 def test_omnibus_survey_script_readonly_and_secret_redaction(self):
  s=hs.BASE_FILES['usr/sbin/rsd0614-survey']
  self.assertTrue(s.startswith('#!/bin/sh\n'))
  for forbidden in ('/dev/mtdblock','mtd write','mtd erase','flash_erase','sysupgrade','AUTOBURN 1','FLW ','ip -s link'):
   self.assertNotIn(forbidden,s)
  self.assertIn('print_flash_layout',s)
  self.assertIn('cat /proc/net/dev',s)
  self.assertIn('iptables -t nat -S',s)
  self.assertIn('BUTTON_HOTPLUG_AND_GPIO',s)
  self.assertIn('SKIP_PROBE: smi',s)
  self.assertIn('PROBE_BUSY_OR_FAILED',s)
  self.assertEqual(re.findall(r'/dev/mtd[0-9]+(?![a-z])',s),[])
  concrete_mtd=set(re.findall(r'/dev/mtd[0-9]+ro\b',s))
  self.assertEqual(concrete_mtd,{'/dev/mtd0ro','/dev/mtd2ro'})
  for name,body in hs.BASE_FILES.items():
   if name!='usr/sbin/rsd0614-survey':
    self.assertNotIn('rsd0614-survey',body,name)
  guide=subprocess.run(['sh','-c',s,'rsd0614-survey','backup-guide'],capture_output=True,text=True)
  self.assertEqual(guide.returncode,0,guide.stderr)
  self.assertIn('Persistent flash is strictly NO-GO',guide.stdout)
  self.assertIn('ssh root@192.168.1.1',guide.stdout)
  self.assertIn('AGENTS.md',guide.stdout)
  bad=subprocess.run(['sh','-c',s,'rsd0614-survey','unknown-subcmd'],capture_output=True,text=True)
  self.assertEqual(bad.returncode,2)
  # U4: verify probe-smi and probe-all succeed cleanly (exit 0) when eth0 and PCIe0/wlan0/wlan1 are active!
  with tempfile.TemporaryDirectory() as td:
   root=Path(td)
   fake_probe=root/'rsd0614_probe';fake_probe.write_text('SMI_STATUS=not_run\nWMAC_STATUS=not_run\nPCIE0_STATUS=not_run\n')
   fake_sys=root/'sys';(fake_sys/'class/net/eth0').mkdir(parents=True);(fake_sys/'class/net/wlan1').mkdir(parents=True);(fake_sys/'bus/pci/devices/0000:01:00.0').mkdir(parents=True)
   (root/'dmesg').write_text('#!/bin/sh\necho "dummy dmesg"\n');(root/'dmesg').chmod(0o755)
   s_mock=(s
    .replace('/proc/rsd0614_probe',str(fake_probe))
    .replace('/sys/class/net/',f'{fake_sys}/class/net/')
    .replace('/sys/bus/pci/devices/',f'{fake_sys}/bus/pci/devices/'))
   r_pa=subprocess.run(['sh','-c',s_mock,'rsd0614-survey','probe-all'],env={'PATH':f'{root}:/usr/bin:/bin'},capture_output=True,text=True)
   self.assertEqual(r_pa.returncode,0,r_pa.stdout+r_pa.stderr)
   for tok in ('SKIP_PROBE: smi','SKIP_PROBE: wmac','SKIP_PROBE: pcie0','=== PROBE_RESULTS ===','=== DMESG_TAIL ==='):
    self.assertIn(tok,r_pa.stdout)
   r_ps=subprocess.run(['sh','-c',s_mock,'rsd0614-survey','probe-smi'],env={'PATH':f'{root}:/usr/bin:/bin'},capture_output=True,text=True)
   self.assertEqual(r_ps.returncode,0,r_ps.stdout+r_ps.stderr)
   self.assertIn('SKIP_PROBE: smi',r_ps.stdout)
 def test_omnibus_survey_patch_applies_and_passes_c_simulation(self):
  mk_text,survey_bytes=build_patched_survey()
  self.assertIn('obj-$(CONFIG_SOC_RTL8197F) += rsd0614_survey.o',mk_text)
  stext=survey_bytes.decode()
  for token in (
   'proc_create("rsd0614_hw_survey", 0400, NULL, &rsd0614_hw_survey_fops)',
   '.write = NULL,',
   'proc_create("rsd0614_probe", 0600, NULL, &rsd0614_probe_fops)',
   'rsd0614_wlan_active(',
   "if (*cmd == '\\0')",
   'RSD0614_MDCIOCR_REG',
   'RSD0614_PINMUX_SMI_GPIO',
   '0x13C2U, 0x0249U',
   'orig_64 = sr_r32(REALTEK_SR_WLAN_EN);',
   'sr_w32(orig_64, REALTEK_SR_WLAN_EN);',
   'if ((ltssm & 0x1fU) == 0x11U)',
  ):self.assertIn(token,stext)
  self.assertNotIn('while (1)',stext)
  self.assertNotIn('write_reg(bus, 0x1322',stext)
  self.assertNotIn('write_reg(phy_id, 0x1322',stext)
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);(root/'arch/mips/realtek').mkdir(parents=True)
   (root/'arch/mips/realtek/rsd0614_survey.c').write_bytes(survey_bytes)
   (root/'sim_survey.c').write_text(SURVEY_SIM_C)
   cc=subprocess.run(['gcc','-std=gnu11','-O2','-Wall','-Wextra','-Werror','-I',str(root),str(root/'sim_survey.c'),'-o',str(root/'sim_survey')],capture_output=True,text=True)
   self.assertEqual(cc.returncode,0,cc.stdout+cc.stderr)
   ex=subprocess.run([str(root/'sim_survey')],capture_output=True,text=True)
   self.assertEqual(ex.returncode,0,ex.stdout+ex.stderr)
 def test_all_local_shell_fragments_parse(self):
  for name,body in hs.BASE_FILES.items():
   if body.startswith('#!'):
    p=subprocess.run(['sh','-n'],input=body,text=True,capture_output=True);self.assertEqual(p.returncode,0,(name,p.stderr))
 def test_make_late_global_reproduction_and_fix(self):
  prefix='DEV_PROFILE := RSD0614\n';suffix='DEV_PROFILE := ACTIONRF1200\nall:\n\t@printf "%s\\n" "$(DEV_PROFILE)"\n'
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'Makefile';p.write_text(prefix+suffix);old=subprocess.check_output(['make','-s','-C',td],text=True).strip();p.write_text(prefix+'all: DEV_PROFILE := $(DEV_PROFILE)\n'+suffix);new=subprocess.check_output(['make','-s','-C',td],text=True).strip();self.assertEqual(old,'ACTIONRF1200');self.assertEqual(new,'RSD0614')
 def test_nor_patch_applies_and_is_conservative(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'drivers/mtd/spi-nor/spi-nor.c';p.parent.mkdir(parents=True);p.write_text('/* bounded fixture using pinned upstream table context */\nstatic const struct flash_info spi_nor_ids[] = {\n\t/* Atmel -- some are (confusingly) marketed as "DataFlash" */\n\t{ "at25fs010",  INFO(0x1f6601, 0, 32 * 1024,   4, SECT_4K) },\n\t{ },\n};\n');run=subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',str(ROOT/'patches'/hs.PATCH_NAME)],cwd=td,text=True,capture_output=True);self.assertEqual(run.returncode,0,run.stdout+run.stderr);t=p.read_text();self.assertIn('INFO(0x684017, 0, 64 * 1024, 128',t);self.assertIn('SPI_NOR_NO_FR | SPI_NOR_SKIP_SFDP',t);self.assertNotIn('SPI_NOR_QUAD_READ',t)
 def test_uart_register_fix_applies_after_full_diagnostic_stack(self):
  d=build_patched_dw8250().decode()
  for token in (
   '#include <linux/of_address.h>',
   'static u32 rtl8197f_read_soc_id(void)',
   'of_find_compatible_node(NULL, NULL, "realtek,rtl819x-sysc")',
   'unsigned int\t\tis_rtl8197f:1;',
   'static int rtl8197f_dl_read(',
   'static void rtl8197f_dl_write(',
   'static int rtl8197f_translate_lcr(struct dw8250_data *d, int value)',
   'unsigned int wlen = value & UART_LCR_WLEN8;',
   'value = (value & ~UART_LCR_WLEN8) | (wlen - 2);',
   'd->last_lcr = value;',
   'static void rtl8197f_diag_irq(',
   'if (!d->is_rtl8197f || d->diag_dumped)',
   'if (d->is_rtl8197f)',
   'bool is_non_vg = ((soc_id & 0xFFFFF000U) == 0x8197F000U);',
   'p->flags |= UPF_SKIP_TEST | UPF_FIXED_TYPE;',
   'data->tx_reg = 9;',
   'data->rx_reg = 9;',
   'data->adjlcr = true;',
   'data->tx_reg = UART_TX;',
   'data->rx_reg = UART_RX;',
   'data->adjlcr = false;',
   'up->dl_read = rtl8197f_dl_read;',
   'up->dl_write = rtl8197f_dl_write;',
   'rtl8197f-uart: soc_id=0x%08x mode=%s tx_reg=%u rx_reg=%u adjlcr=%u\\n',
  ):self.assertIn(token,d)
  for stale in ('p->flags = UPF_SKIP_TEST| UPF_FIXED_TYPE;','if(value == UART_LCR_WLEN7 || value == UART_LCR_WLEN8)','if (!d->adjlcr || d->diag_dumped)'):
   self.assertNotIn(stale,d)
  quirks=d[d.index('static void dw8250_quirks('):d.index('static void dw8250_setup_port(')]
  self.assertNotIn('fifosize',quirks)
 def test_rtl8197f_lcr_translated_before_mmio_write(self):
  d=build_patched_dw8250().decode()
  check_lcr=d[d.index('static void dw8250_check_lcr('):d.index('static int dw_change_offset(')]
  self.assertNotIn('adjlcr',check_lcr);self.assertNotIn('rtl8197f_translate_lcr',check_lcr);self.assertNotIn('last_lcr',check_lcr)
  for fn,end_anchor,mmio in (
   ('static void dw8250_serial_out(','static unsigned int dw8250_serial_in(','writeb(value,'),
   ('static void dw8250_serial_out32(','static unsigned int dw8250_serial_in32(','writel(value,'),
   ('static void dw8250_serial_out32be(','static unsigned int dw8250_serial_in32be(','iowrite32be(value,'),
  ):
   body=d[d.index(fn):d.index(end_anchor)]
   t_idx=body.index('value = rtl8197f_translate_lcr(d, value);');w_idx=body.index(mmio);c_idx=body.index('dw8250_check_lcr(p, value);')
   self.assertLess(t_idx,w_idx,fn);self.assertLess(w_idx,c_idx,fn)
 def test_rtl8197f_soc_id_dispatch_vg_vs_non_vg_c_simulation(self):
  dw_bytes=build_patched_dw8250()
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);(root/'drivers/tty/serial/8250').mkdir(parents=True);(root/'include/linux').mkdir(parents=True);(root/'include/asm').mkdir(parents=True)
   (root/'drivers/tty/serial/8250/8250_dw.c').write_bytes(dw_bytes)
   (root/'include/linux/serial_reg.h').write_bytes((ROOT/'fixtures/linux-4.14.187/include/uapi/linux/serial_reg.h').read_bytes())
   (root/'include/stub_common.h').write_text(DW8250_SIM_STUB_H)
   for hdr in ('linux/device.h','linux/io.h','linux/module.h','linux/serial_8250.h','linux/of.h','linux/of_address.h','linux/of_irq.h','linux/of_platform.h','linux/platform_device.h','linux/slab.h','linux/acpi.h','linux/clk.h','linux/reset.h','linux/pm_runtime.h','asm/byteorder.h'):
    (root/'include'/hdr).write_text('#include "stub_common.h"\n')
   (root/'drivers/tty/serial/8250/8250.h').write_text('#include "stub_common.h"\n')
   (root/'sim.c').write_text(DW8250_SIM_MAIN_C)
   cc=subprocess.run(['gcc','-std=gnu11','-O2','-DCONFIG_PM','-DCONFIG_PM_SLEEP','-Wall','-Wextra','-Wno-unused-function','-Wno-unused-parameter','-Wno-sign-compare','-Werror','-I',str(root/'include'),'-I',str(root),str(root/'sim.c'),'-o',str(root/'sim')],capture_output=True,text=True)
   self.assertEqual(cc.returncode,0,cc.stdout+cc.stderr)
   ex=subprocess.run([str(root/'sim')],capture_output=True,text=True)
   self.assertEqual(ex.returncode,0,ex.stdout+ex.stderr)
 def test_rtl8197f_lcr_translation_preserves_composite_bits(self):
  def translate(value):
   wlen=value & 0x03
   return ((value & ~0x03)|(wlen-2)) if wlen in (2,3) else value
  self.assertEqual(translate(0x13),0x11);self.assertEqual(translate(0x83),0x81);self.assertEqual(translate(0x0b),0x09);self.assertEqual(translate(0x01),0x01)
 def test_builder_v576_volume_separate(self):
  t=(ROOT/'Build-RSD0614.ps1').read_text(encoding='utf-8-sig');self.assertIn('rsd0614-openwrt-builder:v5.1',t);self.assertIn('rsd0614-openwrt-v576-work',t);self.assertIn("-ne 'v5.7.6'",t);self.assertIn('rsd0614.work=v5.7.6',t);self.assertIn('PROJECT_COMMIT=$ProjectCommit',t)
  for old_vol in ('rsd0614-openwrt-v575-work','rsd0614-openwrt-v574-work','rsd0614-openwrt-v573-work','rsd0614-openwrt-v572-work','rsd0614-openwrt-v571-work','rsd0614-openwrt-v570-work','rsd0614-openwrt-v565-work','rsd0614-openwrt-v564-work','rsd0614-openwrt-v563-work','rsd0614-openwrt-v562-work','rsd0614-openwrt-v561-work','rsd0614-openwrt-v560-work','rsd0614-openwrt-v551-work','rsd0614-openwrt-v550-work','rsd0614-openwrt-v542-work','rsd0614-openwrt-v541-work','rsd0614-openwrt-v540-work','rsd0614-openwrt-v539-work','rsd0614-openwrt-v538-work','rsd0614-openwrt-v537-work','rsd0614-openwrt-v532-work','rsd0614-openwrt-v53-work','rsd0614-openwrt-v52-work'):self.assertNotIn(old_vol,t)
  self.assertIn('if (-not $HaveBuilder -or $RebuildBuilder)',t);self.assertNotIn('volume rm',t);self.assertNotIn('volume prune',t)
  hv=json.loads((ROOT/'HOTFIX_VERSION.json').read_text());self.assertEqual(hv['volume'],'rsd0614-openwrt-v576-work');self.assertEqual(hv['volume_label'],'rsd0614.work=v5.7.6');self.assertIn('rsd0614-openwrt-v575-work',hv['preserve_old_volumes'])
 def test_builder_ps1_captures_image_id_before_recording_and_env(self):
  t=(ROOT/'Build-RSD0614.ps1').read_text(encoding='utf-8-sig')
  assign="$ImageId = (& docker image inspect $Image --format '{{.Id}}' | Out-String).Trim()"
  record='$ImageId | Set-Content -Encoding utf8 (Join-Path $Logs "$RunId-builder-image-id.txt")'
  env_arg='"BUILDER_IMAGE_ID=$ImageId"'
  self.assertIn(assign,t);self.assertIn(record,t);self.assertIn(env_arg,t)
  self.assertLess(t.index(assign),t.index(record));self.assertLess(t.index(record),t.index(env_arg))
 def test_build_prefetches_sources_before_parallel_compile(self):
  t=(ROOT/'build-rsd0614-initramfs.sh').read_text();download='STAGE=download; make download V=s';compile='STAGE=compile; make -j"$JOBS" V=s';self.assertIn(download,t);self.assertIn(compile,t);self.assertLess(t.index(download),t.index(compile))
  self.assertIn('STAGE=cache_hydrate',t);self.assertLess(t.index('STAGE=defconfig'),t.index('STAGE=cache_hydrate'));self.assertLess(t.index('STAGE=cache_hydrate'),t.index(download))
  for forbidden_cached in ('build_dir/target-','staging_dir/target-','staging_dir/packages'):self.assertNotIn(forbidden_cached,t)
 def test_deep_audit_runs_before_candidate_result(self):
  t=(ROOT/'build-rsd0614-initramfs.sh').read_text();self.assertLess(t.index('"$PORT_DIR/deep_audit.py"'),t.index("echo 'COMPILE=PASS'"));self.assertIn('export_build_evidence.py',t)
 def test_repo_manifest_matches_current_files(self):
  missing=[];mismatch=[];manifest_files=set()
  for line in (ROOT/'REPO_MANIFEST.sha256').read_text().splitlines():
   if not line.strip():continue
   digest,rel=line.split(None,1);rel=rel.strip();manifest_files.add(rel);path=ROOT/rel
   if not path.is_file():missing.append(rel);continue
   actual=hashlib.sha256(path.read_bytes()).hexdigest()
   if actual!=digest:mismatch.append((rel,digest,actual))
  self.assertEqual(missing,[],f'missing manifest files: {missing}')
  self.assertEqual(mismatch,[],f'manifest hash drift: {mismatch}')
  if (ROOT/'.git').exists():
   r=subprocess.run(['git','-C',str(ROOT),'ls-files'],capture_output=True,text=True)
   if r.returncode==0:
    tracked={p for p in r.stdout.splitlines() if p and p!='REPO_MANIFEST.sha256'}
    self.assertEqual(manifest_files,tracked,f'manifest vs git ls-files drift: extra={sorted(manifest_files-tracked)} omitted={sorted(tracked-manifest_files)}')
   else:
    skip_dirs={'.git','__pycache__','out','logs','_build','ci-out','.vscode','.idea'}
    on_disk={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and not (skip_dirs & set(p.relative_to(ROOT).parts)) and not p.name.endswith(('.pyc','.pyo','.tmp','.log')) and p.name!='REPO_MANIFEST.sha256'}
    self.assertEqual(manifest_files,on_disk,f'manifest vs container tree drift: extra={sorted(manifest_files-on_disk)} omitted={sorted(on_disk-manifest_files)}')
 def test_v576_metadata_and_provenance_wiring(self):
  lock=json.loads((ROOT/'SOURCE_LOCK.json').read_text());self.assertEqual(lock['bundle_version'],'5.7.6');self.assertEqual(lock['persistent_flash'],'NO-GO');self.assertFalse(lock['ram_boot_authorized']);self.assertIn('interface_addrcam_entry',lock['intent'].lower());self.assertIn('scan_tlv',lock['intent'].lower());self.assertIn('read-only',lock['intent'])
  self.assertEqual(hs.BASE_FILES['etc/rsd0614-diagnostic-mode'],'v5.7.6-m3-full-router-repeater-verified-ramboot\n')
  self.assertIn('${ifname}_coexist=0',hs.BASE_FILES['lib/netifd/wireless/rtl8192cd.sh'])
  da_src=(ROOT/'deep_audit.py').read_text()
  self.assertIn("b'v5.7.6-m3-full-router-repeater-verified-ramboot\\n'",da_src)
  self.assertIn("gpio1_phandle=gpio1.get('phandle',b'')",da_src)
  self.assertIn("rstbtn['gpios'][:4]==gpio1_phandle",da_src)
  self.assertIn("sw['gpio-sck'][:4]==gpio1_phandle",da_src)
  self.assertIn("sw['gpio-sda'][:4]==gpio1_phandle",da_src)
  self.assertIn("path.startswith(nor_prefix) and 'reg' in props",da_src)
  self.assertIn("b'SKIP_PROBE: smi' in survey['data']",da_src)
  self.assertIn("b'PROBE_BUSY_OR_FAILED' in survey['data']",da_src)
  self.assertIn("b'RSD0614_REIP_LOCK' in subnet_hp['data']",da_src)
  self.assertIn("b'rsd0614_write_pid' in subnet_hp['data']",da_src)
  self.assertIn("b'rsd0614_all_other_cidrs' in subnet_hp['data']",da_src)
  self.assertIn("b'ifupdate)' in subnet_hp['data']",da_src)
  self.assertIn("b'RSD0614_REIP_WAIT' in subnet_hp['data']",da_src)
  self.assertIn("b'@.values.rollback.token' in subnet_hp['data']",da_src)
  self.assertIn("b'@.values.rollback.timeout' in subnet_hp['data']",da_src)
  self.assertIn("b'10.61.4.1' in subnet_hp['data']",da_src)
  self.assertIn("b'/etc/init.d/dnsmasq reload' in subnet_hp['data']",da_src)
  self.assertIn("b'/sbin/wifi up' in subnet_hp['data']",da_src)
  self.assertIn("b'kill -0' in subnet_hp['data']",da_src)
  self.assertIn("b'${ifname}_coexist=0' in wifish['data']",da_src)
  self.assertIn("b\"uci.set('network','lan','auto_renumber_on_conflict','1');\" in luci_wjs_compact",da_src)
  self.assertIn("b\"if(!net)return;\" in luci_wjs_compact",da_src)
  self.assertIn("b\"if(w.getName()=='lan')continue;\" in luci_30net_compact",da_src)
  self.assertIn("b\"_('MAC-Address'),dev?dev.getMAC():'-')\" in luci_30net_compact",da_src)
  self.assertIn("b\"getWifiNetidByNetname(this.sid)!=null\" in luci_netjs_compact",da_src)
  self.assertIn("b\"varnets=L.toArray(sections[i].network);\" in luci_netjs_compact",da_src)
  self.assertIn("luci_wjs_compact=re.sub(rb'\\s+',b'',luci_wjs)",da_src)
  self.assertIn("b\".filter(function(a){returna=='sae'}).length>0\" in luci_wjs_compact",da_src)
  self.assertIn("b\"if(is_sae&&!(is_psk&&uci.get('wireless',radioDev.getName(),'type')=='rtl8192cd'))\" in luci_wjs_compact",da_src)
  self.assertIn("b\"m.chain('dhcp');\" in luci_wjs_compact",da_src)
  self.assertIn("b\"IPv4subnetconflictdetected:\" in luci_30net_compact",da_src)
  self.assertIn("b'rsd0614-survey: /proc/rsd0614_hw_survey (0400)' in payload",da_src)
  self.assertIn("b'wext\\x00' in rpcd_iwinfo",da_src)
  self.assertIn("b'SAE\\x00' in libiwinfo",da_src)
  self.assertIn("'lib/modules/4.14.187/xt_FLOWOFFLOAD.ko' in byname",da_src)
  rtl_p=(ROOT/'patches/rtl8192cd-4.14-rsd0614.patch').read_text()
  for tok in ('priv->scdb_entry = NULL;','f == priv->scdb_entry || !memcmp(priv->scdb_mac','!priv->pmib->ethBrExtInfo.nat25_disable &&','unsigned char decrypted_data[256];','memcpy(kout, tmp2 + 8, keylen - 8);','for (ie_pos = 2U + (unsigned int)decrypted_data[1]; ie_pos + 2U <= plain_len; )','rsd0614_11h_region(','priv->country_ie_len = 0;','!priv->ss_req_ongoing && !GET_ROOT(priv)->ss_req_ongoing','priv->pmib->dot11nConfigEntry.dot11nComply160M = 0;','if (IS_ROOT_INTERFACE(priv) || !priv->pshare->use_vxd_diff_mac)','CLEAR_ADDR_CAM_USED(priv, priv->interface_addrcam_entry);','ClearADDRCAMHandler(priv, pstat)','delay_refill_rxdesc(priv);','toSetKey = 0;','char kbuf[64];','arp->ar_hln != ETH_ALEN','Adapter->interface_addrcam_entry = -1;','GET_VXD_PRIV(priv)->interface_addrcam_entry = -1;','priv->pvap_priv[idx]->interface_addrcam_entry = -1;','Adapter->pvxd_priv->interface_addrcam_entry = -1;','Adapter->pvap_priv[i]->interface_addrcam_entry = -1;','int is_m3_retry = 0;','if (!is_m3_retry)','phw->rx_infoL[cur_host_idx].pbuf = NULL;','(cur_q->host_idx + cur_q->rxbd_ok_cnt) % cur_q->total_rxbd_num','if (opt_len == 0 || opt_len > (unsigned int)len)'):
   self.assertIn(tok,rtl_p)
  seed=(ROOT/'seed-rsd0614-initramfs.config').read_text()
  for tok in ('CONFIG_PACKAGE_uhttpd-mod-lua=y','CONFIG_PACKAGE_relayd=y','CONFIG_PACKAGE_luci-proto-relay=y','CONFIG_PACKAGE_iwinfo=y','# CONFIG_KERNEL_CGROUPS is not set','# CONFIG_KERNEL_SWAP is not set'):
   self.assertIn(tok,seed)
  build=(ROOT/'build-rsd0614-initramfs.sh').read_text();self.assertIn('PORT_INPUT_FINGERPRINT.txt',build);self.assertIn('build-rsd0614-initramfs.sh',build);self.assertIn('--port-fingerprint',build);self.assertIn('--project-commit',build);self.assertIn('--builder-image-id',build);self.assertIn('STAGE=wifi_driver_stage',build);self.assertIn('STAGE=feeds_stage',build);self.assertIn('iwinfo-wext-rsd0614.patch',build);self.assertIn('rpcd-iwinfo-wext-rsd0614.patch',build);self.assertIn('LUCI_60WIFI_30NET_NETWORK_AND_RELAY_JS: PASS',build);self.assertIn('luci-proto-relay',build);self.assertIn("hwtype == 'rtl8192cd'",build);self.assertIn("hwtype != 'rtl8192cd'",build);self.assertIn('htmodelist.VHT80 = true;',build);self.assertIn('DROPBEAR_DEFERRED_START_98: PASS',build);self.assertIn('$DONOR_COMMIT',build);self.assertIn('$LUCI_COMMIT',build);self.assertIn('$PACKAGES_COMMIT',build);self.assertIn('toolchain-*.tar.zst',build)
  wrapper_raw=(ROOT/'Build-RSD0614.ps1').read_bytes();self.assertTrue(wrapper_raw.startswith(b'\xef\xbb\xbf'))
  wrapper=wrapper_raw.decode('utf-8-sig');self.assertIn('BUILDER_IMAGE_ID=',wrapper);self.assertIn('PROJECT_COMMIT=$ProjectCommit',wrapper)
  workflow=(ROOT/'.github/workflows/build-initramfs.yml').read_text();self.assertIn('BUILDER_IMAGE_ID=',workflow);self.assertIn('PROJECT_COMMIT=$GITHUB_SHA',workflow);self.assertIn("default: '4'",workflow);self.assertIn("JOBS=${{ inputs.jobs || '4' }}",workflow);self.assertIn('actions/cache@v4',workflow);self.assertIn('-e CACHE_DIR=/cache',workflow);self.assertIn('Compute upstream-only cache keys',workflow);self.assertIn('rsd0614-tc-v2-',workflow);self.assertIn('rsd0614-dl-v2-',workflow)
  for doc_rel in ('README.md','docs/CURRENT_STATUS.md','docs/BUILD_LOCAL.md'):
   self.assertNotIn('0x80e00000',(ROOT/doc_rel).read_text().lower(),doc_rel)
 def test_deep_audit_executes_real_audit_and_catches_phandle_and_mtd_tampering(self):
  import deep_audit as da
  import lzma
  def build_fdt(root_spec):
   strs=bytearray();str_off={};st=bytearray()
   def add_str(k):
    if k not in str_off:
     str_off[k]=len(strs);strs.extend(k.encode('ascii')+b'\0')
    return str_off[k]
   def pad4(buf):
    while len(buf)%4:buf.append(0)
   def emit(name,props,children):
    st.extend(struct.pack('>I',1));st.extend(name.encode('ascii')+b'\0');pad4(st)
    for k,v in props.items():
     st.extend(struct.pack('>III',3,len(v),add_str(k)));st.extend(v);pad4(st)
    for cname,cprops,cchildren in children:
     emit(cname,cprops,cchildren)
    st.extend(struct.pack('>I',2))
   emit('',root_spec[0],root_spec[1])
   st.extend(struct.pack('>I',9))
   rsv=bytes(16);off_rsv=40;off_struct=off_rsv+len(rsv);off_str=off_struct+len(st);total=off_str+len(strs)
   hdr=struct.pack('>10I',0xd00dfeed,total,off_struct,off_str,off_rsv,17,16,0,len(strs),len(st))
   return hdr+rsv+bytes(st)+bytes(strs)
  def build_cpio(items):
   out=bytearray();ino=1
   def pad4(buf):
    while len(buf)%4:buf.append(0)
   for name,mode,data in items:
    nb=name.encode('utf-8')+b'\0'
    hdr=f'070701{ino:08x}{mode:08x}{0:08x}{0:08x}{1:08x}{0:08x}{len(data):08x}{0:08x}{0:08x}{0:08x}{0:08x}{len(nb):08x}{0:08x}'.encode('ascii')
    out.extend(hdr);out.extend(nb);pad4(out);out.extend(data);pad4(out);ino+=1
   tb=b'TRAILER!!!\0'
   out.extend(f'070701{0:08x}{0:08x}{0:08x}{0:08x}{1:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{len(tb):08x}{0:08x}'.encode('ascii'))
   out.extend(tb);pad4(out)
   return bytes(out)
  def build_flash_blob():
   buf=bytearray(b'Linux version 4.14.187 (rsd0614-sim)\x00\x00printk\x00kmalloc\x00maxLen088c=%04x\x00rsd0614_hw_survey\x00rsd0614_probe\x00rsd0614-survey: /proc/rsd0614_hw_survey (0400)\x00')
   while len(buf)%4:buf.append(0)
   rows=[]
   entries=[('w25q64',b'\xef\x40\x17',3,65536,128,256,0,0),('bh25q64',b'\x68\x40\x17',3,65536,128,256,0,0x2008)]+[(f'f{i:02d}',bytes([0x01,0x20,i]),3,65536,16,256,0,0) for i in range(82)]
   offs=[]
   for nm,_,_,_,_,_,_,_ in entries:
    offs.append(len(buf));buf.extend(nm.encode('ascii')+b'\0')
   while len(buf)%4:buf.append(0)
   for off,(_,ident,idlen,sector,nsectors,page,addr,flags) in zip(offs,entries):
    rows.append(struct.pack('<I6sBxI4H',0x80000000+off,ident.ljust(6,b'\0'),idlen,sector,nsectors,page,addr,flags))
   buf.extend(b''.join(rows));buf.extend(bytes(24))
   return bytes(buf)
  def make_image(rst_phandle=2,sck_phandle=2,extra_mtd_child=None):
   mtd_children=[
    (f'partition@{off:x}',{'label':nm.encode('ascii')+b'\0','reg':struct.pack('>II',off,sz),'read-only':b''},[])
    for nm,(off,sz) in da.PARTS.items()
   ]
   if extra_mtd_child is not None:
    mtd_children.append(extra_mtd_child)
   fdt=build_fdt((
    {'compatible':b'rockspace,rsd0614\0','model':b'Rock Space RSD0614 V1.0\0'},
    [
     ('memory',{'device_type':b'memory\0','reg':struct.pack('>II',0,0x4000000)},[]),
     ('chosen',{'bootargs':b'console=ttyS0,115200\0'},[]),
     ('serial@18147000',{'compatible':b'realtek,rtl8197f-uart\0snps,dw-apb-uart\0','reg':struct.pack('>II',0x18147000,0x100),'interrupts':struct.pack('>I',9),'reg-io-width':struct.pack('>I',4),'reg-shift':struct.pack('>I',2),'clock-frequency':struct.pack('>I',100000000),'status':b'okay\0'},[]),
     ('spi@18143000',{'status':b'okay\0'},[('m25p80@0',{'compatible':b'jedec,spi-nor\0','reg':struct.pack('>I',0),'spi-max-frequency':struct.pack('>I',25000000)},mtd_children)]),
     ('soc',{},[
      ('gpio-controller@3500',{'status':b'okay\0','phandle':struct.pack('>I',1)},[]),
      ('gpio-controller@351C',{'status':b'okay\0','phandle':struct.pack('>I',2)},[]),
     ]),
     ('gpio-keys-polled',{},[('reset',{'label':b'reset\0','linux,code':struct.pack('>I',0x198),'gpios':struct.pack('>III',rst_phandle,4,1)},[])]),
     ('rtl8367b',{'compatible':b'realtek,rtl8367b\0','cpu_port':struct.pack('>I',6),'gpio-sck':struct.pack('>III',sck_phandle,24,0),'gpio-sda':struct.pack('>III',2,23,0)},[]),
     ('pcie_clk',{'clock-frequency':struct.pack('>I',40000000)},[]),
     ('ethernet@18010000',{'status':b'okay\0'},[]),
     ('pcie-controller@18b00000',{'status':b'okay\0'},[]),
     ('pcie-controller@18b20000',{'status':b'disabled\0'},[]),
     ('wmac@18640000',{'status':b'okay\0','compatible':b'realtek,rtl8197g-wlan\0','reg':struct.pack('>II',0x18640000,0x40000)},[]),
    ],
   ))
   exec_files={'usr/sbin/rsd0614-survey','etc/init.d/rsd0614-net','etc/rc.button/reset','etc/hotplug.d/iface/35-rsd0614-subnet-check','lib/netifd/wireless/rtl8192cd.sh','etc/init.d/done'}
   items=[]
   for rel,txt in hs.BASE_FILES.items():
    items.append((rel,0o100755 if rel in exec_files else 0o100644,txt.encode('utf-8')))
   ko_blob=make_elf32_le_mips_ko()+bytes(66000)
   luci_wjs=b"rtl8192cd VHT80 nat25_disable uci.unset('wireless',section_id,'band'); .replace(/[+-]$/,'') 'range(0,64)' var rtl_unsup=null; rtl_bssid.depends('mode','sta') unshift('auto','auto',true) .filter(function(a){return a=='sae'}).length>0 if(is_sae&&!(is_psk&&uci.get('wireless',radioDev.getName(),'type')=='rtl8192cd')) m.chain('dhcp'); uci.set('wireless',radioDev.getName(),'channel',String(bss.channel)); uci.set('dhcp',nameval,'ignore','1'); if(!net)return; form.Flag,'reip' uci.set('network','lan','auto_renumber_on_conflict','1');"
   extra_files=[
    ('init',0o100755,b'#!/bin/sh\nexport INITRAMFS=1\n'),
    ('etc/inittab',0o100644,b'::sysinit:/etc/init.d/rcS S boot\n'),
    ('etc/init.d/boot',0o100755,b'#!/bin/sh\nconfig_generate\nkmodloader\n'),
    ('etc/board.d/99-default_network',0o100644,b'board_config_flush\n'),
    ('lib/preinit/80_mount_root',0o100644,b'[ "$INITRAMFS" = "1" ] || boot_hook_add preinit_main do_mount_root\n'),
    ('lib/modules/4.14.187/xt_FLOWOFFLOAD.ko',0o100644,b'elf'),
    ('lib/modules/4.14.187/pppoe.ko',0o100644,b'elf'),
    ('usr/sbin/odhcp6c',0o100755,b'elf'),
    ('lib/modules/4.14.187/rtl8192cd.ko',0o100644,ko_blob),
    ('etc/modules.d/60-rtl8192cd-rsd0614',0o100644,b'rtl8192cd\n'),
    ('www/luci-static/resources/view/network/wireless.js',0o100644,luci_wjs),
    ('www/luci-static/resources/view/status/include/60_wifi.js',0o100644,b"net.getActiveBSSID()&&net.getActiveBSSID()!='00:00:00:00:00:00'"),
    ('www/luci-static/resources/view/status/include/30_network.js',0o100644,b"IPv4 subnet conflict detected: if(w.getName()=='lan')continue; _('MAC-Address'),dev?dev.getMAC():'-')"),
    ('www/luci-static/resources/network.js',0o100644,b'getWifiNetidByNetname(this.sid)!=null var nets=L.toArray(sections[i].network);'),
    ('www/luci-static/resources/protocol/relay.js',0o100644,b'network.instantiateDevice(deviceNames[i]) flow_offloading=0'),
    ('usr/lib/libiwinfo.so',0o100644,b'/proc/%s/sta_info\x00/proc/%s/mib_auth\x00SAE\x00OWE\x00'),
    ('usr/lib/rpcd/iwinfo.so',0o100644,b'\x00wext\x00'),
    ('etc/init.d/dropbear',0o100755,b'#!/bin/sh\nSTART=98\n'),
    ('usr/sbin/iwpriv',0o100755,b'elf'),
    ('usr/sbin/relayd',0o100755,b'elf'),
    ('usr/bin/iwinfo',0o100755,b'elf'),
    ('usr/sbin/uhttpd',0o100755,b'elf'),
    ('usr/lib/uhttpd_lua.so',0o100644,b'elf'),
    ('www/cgi-bin/luci',0o100755,b'#!/usr/bin/lua\n'),
   ]+[(f'usr/share/pad_{i:02d}',0o100644,b'x') for i in range(85)]
   items.extend(extra_files)
   def lzma1_no_eopm(data,dict_size=1<<16):
    is_match=[1024];lit=[1024]*256;low=0;rng=0xFFFFFFFF;cache_size=1;cache=0;out=bytearray()
    def shift_low():
     nonlocal low,cache_size,cache
     if low<0xFF000000 or low>0xFFFFFFFF:
      temp=cache;carry=low>>32
      while True:
       out.append((temp+carry)&0xFF);temp=0xFF;cache_size-=1
       if cache_size==0:break
      cache=(low>>24)&0xFF
     cache_size+=1;low=(low&0xFFFFFF)<<8
    for b in data:
     p=is_match[0];bound=(rng>>11)*p;rng=bound;is_match[0]=p+((2048-p)>>5)
     if rng<0x01000000:rng<<=8;shift_low()
     sym=1
     for sh in (7,6,5,4,3,2,1,0):
      bit=(b>>sh)&1;p=lit[sym];bound=(rng>>11)*p
      if bit==0:rng=bound;lit[sym]=p+((2048-p)>>5)
      else:low+=bound;rng-=bound;lit[sym]=p-(p>>5)
      if rng<0x01000000:rng<<=8;shift_low()
      sym=(sym<<1)|bit
    for _ in range(5):shift_low()
    return struct.pack('<BIQ',0,dict_size,len(data))+bytes(out)
   payload=build_flash_blob()+build_cpio(items)+fdt
   comp=lzma1_no_eopm(payload)
   return comp+bytes(max(0,70000-len(comp)))
  rep_ok=da.audit(make_image())
  failed_ok=[c for c in rep_ok['checks'] if not c['pass']]
  self.assertEqual(rep_ok['offline_policy_result'],'PASS',f'expected PASS, failed: {failed_ok}')
  self.assertEqual(len(rep_ok['checks']),32)
  self.assertEqual(rep_ok['boot_qualification'],'NOT YET VERIFIED')
  self.assertFalse(rep_ok['ram_boot_authorized'])
  rep_bad_rst=da.audit(make_image(rst_phandle=1))
  self.assertEqual(rep_bad_rst['offline_policy_result'],'FAIL')
  self.assertFalse(dict((c['check'],c['pass']) for c in rep_bad_rst['checks'])['GPIO-and-verified-reset-button'])
  rep_bad_smi=da.audit(make_image(sck_phandle=1))
  self.assertEqual(rep_bad_smi['offline_policy_result'],'FAIL')
  self.assertFalse(dict((c['check'],c['pass']) for c in rep_bad_smi['checks'])['RTL8367S-switch-exact-SMI-and-cpu-port'])
  rep_bad_mtd=da.audit(make_image(extra_mtd_child=('evil@0',{'label':b'evil\0','reg':struct.pack('>II',0,0x10000)},[])))
  self.assertEqual(rep_bad_mtd['offline_policy_result'],'FAIL')
  self.assertFalse(dict((c['check'],c['pass']) for c in rep_bad_mtd['checks'])['six-exact-readonly-partitions'])
 def test_v576_rtl8192cd_d1_to_d5_and_scan_tlv_c_simulation(self):
  patch_text=(ROOT/'patches/rtl8192cd-4.14-rsd0614.patch').read_text()
  # Verify D1-D5 and WEXT giwname/giwtxpow tokens are present in patch
  for tok in ('rtl_giwname','rtl_giwtxpow','priv->interface_addrcam_entry = -1;','GET_VXD_PRIV(priv)->interface_addrcam_entry = -1;','priv->pvap_priv[idx]->interface_addrcam_entry = -1;','Adapter->pvxd_priv->interface_addrcam_entry = -1;','Adapter->pvap_priv[i]->interface_addrcam_entry = -1;','int is_m3_retry = 0;','pStaInfo->clientHndshkDone = TRUE;','if (!is_m3_retry)','phw->rx_infoL[cur_host_idx].pbuf = NULL;','(cur_q->host_idx + cur_q->rxbd_ok_cnt) % cur_q->total_rxbd_num','RESTORE_INT(flags);'):
   self.assertIn(tok,patch_text)
  # Extract exact patched scan_tlv() function from 8192cd_br_ext.c hunk
  start_idx=patch_text.index(' static unsigned char *scan_tlv(')
  fn_lines=[]
  for raw in patch_text[start_idx:].splitlines():
   if raw.startswith('-'):continue
   line=raw[1:] if raw.startswith((' ','+')) else raw
   fn_lines.append(line)
   if line=='}':break
  scan_tlv_c='\n'.join(fn_lines)+'\n'
  self.assertIn('opt_len == 0 || opt_len > (unsigned int)len',scan_tlv_c)
  c_prog=(
   '#include <assert.h>\n#include <stddef.h>\n#include <stdint.h>\n'
   +scan_tlv_c+
   'int main(void) {\n'
   '  unsigned char zero_len[16] = {1, 0, 2, 1, 0xaa, 0xbb, 0xcc, 0xdd};\n'
   '  assert(scan_tlv(zero_len, 16, 2, 1) == NULL);\n'
   '  unsigned char len_one[1] = {1};\n'
   '  assert(scan_tlv(len_one, 1, 1, 1) == NULL);\n'
   '  assert(scan_tlv(len_one, 0, 1, 1) == NULL);\n'
   '  unsigned char trunc[8] = {1, 2, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff};\n'
   '  assert(scan_tlv(trunc, 8, 1, 2) == NULL);\n'
   '  unsigned char valid[16] = {1, 1, 0,0,0,0,0,0, 2, 1, 0xde,0xad,0xbe,0xef,0x11,0x22};\n'
   '  unsigned char *p = scan_tlv(valid, 16, 2, 1);\n'
   '  assert(p == valid + 10 && p[0] == 0xde && p[1] == 0xad);\n'
   '  assert(scan_tlv(valid, 16, 9, 1) == NULL);\n'
   '  return 0;\n'
   '}\n'
  )
  # Also verify K18 spi-sheipa wait_busy SR_TXE/timeout error propagation & fast abort in C
  k18_patch=(ROOT/'patches'/hs.VG_RGMII_PCIE_PATCH_NAME).read_text()
  for tok in ('if (sheipa_xfer_err)\n+\t\treturn 0;','spi_flash_map->ssienr = 0;\n+\t\t\tsheipa_xfer_err = -EIO;','while (t > 0 && !sheipa_xfer_err)','if (tmp > 0 && !sheipa_xfer_err)'):
   self.assertIn(tok,k18_patch)
  k18_c=(
   '#include <assert.h>\n#include <stdint.h>\n#define EIO 5\n'
   'struct regs { uint32_t ssienr; uint32_t sr; };\n'
   'static struct regs g_regs;\n'
   'static int sheipa_xfer_err, g_getdr_calls, g_loop_iters;\n'
   'static void wait_busy_sim(int txe, int hang) {\n'
   '  int timeout = 100;\n'
   '  while (timeout--) {\n'
   '    if (txe) { g_regs.ssienr = 0; sheipa_xfer_err = -EIO; return; }\n'
   '    if (!hang) return;\n'
   '  }\n'
   '  g_regs.ssienr = 0; sheipa_xfer_err = -EIO;\n'
   '}\n'
   'static uint32_t getdr_sim(void) {\n'
   '  if (sheipa_xfer_err) return 0;\n'
   '  g_getdr_calls++;\n'
   '  return 0x12345678u;\n'
   '}\n'
   'int main(void) {\n'
   '  /* Case 1: SR_TXE -> ssienr cleared, -EIO set, getdr short-circuits, loop aborts immediately */\n'
   '  g_regs.ssienr = 1; sheipa_xfer_err = 0; g_getdr_calls = 0; g_loop_iters = 0;\n'
   '  wait_busy_sim(1, 0);\n'
   '  assert(g_regs.ssienr == 0 && sheipa_xfer_err == -EIO);\n'
   '  assert(getdr_sim() == 0 && g_getdr_calls == 0);\n'
   '  int t = 64;\n'
   '  while (t > 0 && !sheipa_xfer_err) { g_loop_iters++; t--; }\n'
   '  assert(g_loop_iters == 0);\n'
   '  /* Case 2: timeout -> ssienr cleared, -EIO set, loop breaks after first failure */\n'
   '  g_regs.ssienr = 1; sheipa_xfer_err = 0; g_loop_iters = 0; t = 64;\n'
   '  while (t > 0 && !sheipa_xfer_err) { g_loop_iters++; wait_busy_sim(0, 1); t--; }\n'
   '  assert(g_loop_iters == 1 && g_regs.ssienr == 0 && sheipa_xfer_err == -EIO);\n'
   '  return 0;\n'
   '}\n'
  )
  with tempfile.TemporaryDirectory() as td:
   root=Path(td)
   for name,src in (('sim_scan_tlv',c_prog),('sim_k18',k18_c)):
    cfile=root/f'{name}.c';binf=root/name;cfile.write_text(src)
    cc=subprocess.run(['gcc','-std=gnu11','-O2','-Wall','-Wextra','-Werror',str(cfile),'-o',str(binf)],capture_output=True,text=True)
    self.assertEqual(cc.returncode,0,cc.stdout+cc.stderr)
    ex=subprocess.run([str(binf)],capture_output=True,text=True)
    self.assertEqual(ex.returncode,0,ex.stdout+ex.stderr)
class TreeTransactionTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.tree=self.root/'openwrt';self.tree.mkdir();self.audit=self.root/'audit';target=self.tree/'target/linux/realtek';(target/'base-files/etc/init.d').mkdir(parents=True);(target/'base-files/etc/init.d/dir842-asic').write_text('fixture old script');(target/'image').mkdir();(target/'image/Makefile').write_text('DEVICE_VARS += IMAGE_SIZE\ndefine Device/RSD0614\nendef\n');(target/'rtl8197f').mkdir();(target/'rtl8197f/config-4.14').write_text('CONFIG_NET_RTL819X=y\n');irq=target/'files-4.14/arch/mips/realtek/irq.c';irq.parent.mkdir(parents=True);irq.write_text(hs.IRQ_UNSAFE_BLOCK+'\n');boot=self.tree/'package/base-files/files/etc/init.d/boot';boot.parent.mkdir(parents=True);boot.write_text('#!/bin/sh /etc/rc.common\nboot() {\n'+hs.BOOT_MOUNT_ROOT_LINE+'\t/sbin/kmodloader\n}\n');defaultnet=self.tree/'package/base-files/files/etc/board.d/99-default_network';defaultnet.parent.mkdir(parents=True);defaultnet.write_text('. /lib/functions/uci-defaults.sh\nboard_config_update\n'+hs.DEFAULT_NETWORK_UNSAFE+'board_config_flush\n')
  def git(*a):return subprocess.check_output(['git','-C',str(self.tree),*a],text=True,stderr=subprocess.DEVNULL).strip()
  git('init','-q');git('add','.');git('-c','user.name=Fixture','-c','user.email=test@example.invalid','commit','-qm','fixture');self.head=git('rev-parse','HEAD');self.target=target
 def tearDown(self):self.tmp.cleanup()
 def test_real_filesystem_isolation(self):
  result=hs.harden(self.tree,ROOT,self.audit,expected=self.head);self.assertEqual({r['path'] for r in hs.tree_records(self.target/'base-files')},set(hs.BASE_FILES));self.assertIn(hs.IRQ_SAFE_BLOCK,(self.target/'files-4.14/arch/mips/realtek/irq.c').read_text());self.assertNotIn('mount_root',(self.tree/'package/base-files/files/etc/init.d/boot').read_text());self.assertNotIn("ucidef_set_interface_lan 'eth0'",(self.tree/'package/base-files/files/etc/board.d/99-default_network').read_text());self.assertTrue((Path(result['retained_source_backup'])/'etc/init.d/dir842-asic').exists());self.assertFalse((self.target/'base-files/etc/init.d/dir842-asic').exists());self.assertEqual((self.target/'base-files').stat().st_mode&0o777,0o755);self.assertEqual((self.target/'base-files/usr/sbin/rsd0614-survey').stat().st_mode&0o777,0o755);self.assertEqual((self.target/'base-files/etc/init.d/rsd0614-net').stat().st_mode&0o777,0o755);self.assertEqual((self.target/'base-files/etc/rc.button/reset').stat().st_mode&0o777,0o755);self.assertEqual((self.target/'base-files/etc/hotplug.d/iface/35-rsd0614-subnet-check').stat().st_mode&0o777,0o755);self.assertEqual((self.target/'base-files/lib/netifd/wireless/rtl8192cd.sh').stat().st_mode&0o777,0o755);self.assertTrue((self.target/'patches-4.14'/hs.VG_RGMII_PCIE_PATCH_NAME).is_file());self.assertTrue((self.target/'patches-4.14'/hs.SURVEY_PATCH_NAME).is_file());hs.harden(self.tree,ROOT,self.audit,expected=self.head);self.assertEqual({r['path'] for r in hs.tree_records(self.target/'base-files')},set(hs.BASE_FILES))
 def test_bad_revision_no_mutation(self):
  before=hs.tree_records(self.target)
  with self.assertRaises(ValueError):hs.harden(self.tree,ROOT,self.audit,expected='0'*40)
  self.assertEqual(hs.tree_records(self.target),before)
 def test_bad_anchor_no_mutation(self):
  (self.target/'image/Makefile').write_text('invalid');before=hs.tree_records(self.target)
  with self.assertRaises(ValueError):hs.harden(self.tree,ROOT,self.audit,expected=self.head)
  self.assertEqual(hs.tree_records(self.target),before)
 def test_bad_irq_anchor_no_mutation(self):
  irq=self.target/'files-4.14/arch/mips/realtek/irq.c';irq.write_text('unexpected irq source');before=hs.tree_records(self.tree)
  with self.assertRaises(ValueError):hs.harden(self.tree,ROOT,self.audit,expected=self.head)
  self.assertEqual(hs.tree_records(self.tree),before)
 def test_bad_boot_anchor_no_mutation(self):
  boot=self.tree/'package/base-files/files/etc/init.d/boot';boot.write_text('unexpected boot source');before=hs.tree_records(self.tree)
  with self.assertRaises(ValueError):hs.harden(self.tree,ROOT,self.audit,expected=self.head)
  self.assertEqual(hs.tree_records(self.tree),before)
 def test_bad_default_network_anchor_no_mutation(self):
  p=self.tree/'package/base-files/files/etc/board.d/99-default_network';p.write_text('unexpected default network source');before=hs.tree_records(self.tree)
  with self.assertRaises(ValueError):hs.harden(self.tree,ROOT,self.audit,expected=self.head)
  self.assertEqual(hs.tree_records(self.tree),before)
 def test_symlink_target_refused(self):
  original=self.target/'rtl8197f/config-4.14';original.unlink();external=self.root/'important';external.write_text('preserve');original.symlink_to(external)
  with self.assertRaises(ValueError):hs.harden(self.tree,ROOT,self.audit,expected=self.head)
  self.assertEqual(external.read_text(),'preserve')
 def test_backup_inside_source_refused(self):
  with self.assertRaises(ValueError):hs.harden(self.tree,ROOT,self.tree/'audit',expected=self.head)
def make_elf32_le_mips_ko(undef_syms=('printk','kmalloc'),defined_syms=('rtl8192cd_proc_init','rtl_giwname','rtl_giwtxpow','rtl8192cd_get_wireless_stats','nat25_handle_frame','wlan_sta_state_notify'),license_str='GPL',bss_size=65536):
 shstr=bytearray(b'\x00')
 def add_s(buf,s):
  off=len(buf);buf.extend(s.encode('ascii')+b'\x00');return off
 n_shstr=add_s(shstr,'.shstrtab');n_str=add_s(shstr,'.strtab');n_sym=add_s(shstr,'.symtab');n_mod=add_s(shstr,'.modinfo');n_bss=add_s(shstr,'.bss')
 strtab=bytearray(b'\x00');syms=[struct.pack('<IIIBBH',0,0,0,0,0,0)]
 for s in undef_syms:
  syms.append(struct.pack('<IIIBBH',add_s(strtab,s),0,0,(1<<4)|0,0,0))
 for s in defined_syms:
  syms.append(struct.pack('<IIIBBH',add_s(strtab,s),0,16,(1<<4)|2,0,4))
 symtab=b''.join(syms)
 modinfo=(f'license={license_str}\x00depends=\x00').encode('ascii')
 body=bytearray(52)
 def append_sec(raw):
  while len(body)%4:body.append(0)
  off=len(body);body.extend(raw);return off,len(raw)
 o_shstr,s_shstr=append_sec(shstr)
 o_str,s_str=append_sec(strtab)
 o_sym,s_sym=append_sec(symtab)
 o_mod,s_mod=append_sec(modinfo)
 while len(body)%4:body.append(0)
 shoff=len(body)
 shdrs=[
  struct.pack('<10I',0,0,0,0,0,0,0,0,0,0),
  struct.pack('<10I',n_shstr,3,0,0,o_shstr,s_shstr,0,0,1,0),
  struct.pack('<10I',n_str,3,0,0,o_str,s_str,0,0,1,0),
  struct.pack('<10I',n_sym,2,0,0,o_sym,s_sym,2,1,4,16),
  struct.pack('<10I',n_mod,1,0,0,o_mod,s_mod,0,0,1,0),
  struct.pack('<10I',n_bss,8,3,0,0,bss_size,0,0,16,0),
 ]
 body.extend(b''.join(shdrs))
 ehdr=struct.pack('<16sHHIIIIIHHHHHH',b'\x7fELF\x01\x01\x01'+bytes(9),1,8,1,0,0,shoff,0,52,0,0,40,len(shdrs),1)
 body[:52]=ehdr
 return bytes(body)
class ExportEvidenceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.patched_dw8250=build_patched_dw8250()
  _,cls.patched_survey=build_patched_survey()
  cls.serial_reg_bytes=(ROOT/'fixtures/linux-4.14.187/include/uapi/linux/serial_reg.h').read_bytes()
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.tree=self.root/'tree';self.out=self.root/'out';self.linux=self.tree/'build_dir/target-mipsel_24kc_musl/linux-realtek_rtl8197f/linux-4.14.187';self.linux.mkdir(parents=True);(self.linux/'.config').write_text('CONFIG_MTD_SPI_NOR=y\nCONFIG_SPI_SHEIPA=y\nCONFIG_SOC_RTL8197F=y\nCONFIG_SERIAL_8250=y\nCONFIG_SERIAL_8250_CONSOLE=y\nCONFIG_SERIAL_8250_DW=y\nCONFIG_NET_RTL819X=y\nCONFIG_RTL8366_SMI=y\nCONFIG_RTL8367B_PHY=y\nCONFIG_PCI=y\nCONFIG_WIRELESS=y\nCONFIG_WIRELESS_EXT=y\n')
  smap_lines=['80001000 r __ksymtab_printk','80001008 r __ksymtab_kmalloc']+[f'{0x80002000+i*8:08x} r __ksymtab_sym_{i}' for i in range(600)]
  (self.linux/'System.map').write_text('\n'.join(smap_lines)+'\n')
  (self.linux/'vmlinux').write_text('explicit fixture')
  for n in ('vmlinux-initramfs.elf','vmlinux-initramfs.debug'):(self.linux.parent/n).write_text('explicit fixture')
  wifidir=self.linux.parent/'rtl8192cd-rsd0614'
  for sub in ('linux6','core','WlanHAL/RTL88XX/RTL8814B','WlanHAL/RTL88XX/RTL8197G'):(wifidir/sub).mkdir(parents=True)
  (wifidir/'rtl8192cd.ko').write_bytes(make_elf32_le_mips_ko())
  (wifidir/'linux6/rtl8192cd_board.c').write_text('get_mtd_device_nm("cfg")\nmtd_read(mtd, 0, 0x10000, &retlen, buf)\nput_mtd_device(mtd)\nrockspace,rsd0614\nmac_pton(ascii_mac, addr)\nkeeping fallback\n')
  (wifidir/'linux6/rtl8197f_soc.c').write_text('0xB8003000\n0xB8003004\n& ~BIT(29)\nBIT(29)\n')
  (wifidir/'linux6/rtl8192cd_core.c').write_text('rtl8192cd_init_one(NULL, NULL, wdev, -1)\nrtl8192cd_init_one(NULL, NULL, wdev, vidx)\n')
  (wifidir/'core/core.h').write_text('#define GET_BR_PORT(netdev) (br_port_exists(netdev) ? br_port_get_rcu(netdev) : NULL)\n')
  (wifidir/'8192cd.h').write_text('if (i >= 0 && i < ADDR_CAM_ENTRY_NUM)\n')
  (wifidir/'8192cd_br_ext.c').write_text('br_port->br->dev->dev_addr\nif (skb_tailroom(skb) < 6) return;\nend_option(dhcph->options, opts_len)\nget_dhcp_option_bounded\noptionptr[i + OPT_LEN]\nulen >= sizeof(udphdr)\npriv->scdb_entry = NULL;\nf == priv->scdb_entry || !memcmp(priv->scdb_mac\nelse if (GET_BR_PORT(priv->dev) && memcmp(priv->br_mac, GET_MY_HWADDR, ETH_ALEN))\narp->ar_hln != ETH_ALEN\nif (opt_len == 0 || opt_len > (unsigned int)len)\n')
  (wifidir/'core/8192cd_core_rx.c').write_text('if (!priv->pmib->ethBrExtInfo.nat25_disable &&\n                        !priv->pmib->ethBrExtInfo.nat25sc_disable)\ndelay_refill_rxdesc(priv);\nphw->rx_infoL[cur_host_idx].pbuf = NULL;\n(cur_q->host_idx + cur_q->rxbd_ok_cnt) % cur_q->total_rxbd_num\n')
  (wifidir/'8192cd_11h.c').write_text('rsd0614_11h_region(\npriv->country_ie_len = 0;\n')
  (wifidir/'8812_hw.c').write_text('if ((priv->pmib->dot11DFSEntry.CAC_enable) && 1)\n')
  (wifidir/'8192cd_security.c').write_text('if (pmib->dot11GroupKeysTable.keyInCam)\n')
  (wifidir/'WlanHAL/RTL88XX/Hal88XXIsr.c').write_text('pHalData->IntArray[8] = 0;\n')
  (wifidir/'8192cd_sme.c').write_text('unsigned int wf_len = (pfrinfo->pktlen > PROBE_FRAME_SIZE) ? PROBE_FRAME_SIZE : pfrinfo->pktlen;\nGET_ROOT(priv)->auto_channel == 1\nunsigned int bss_akm_suite = 0;\nlen >= 18 && (WPA_GET_LE16(p + 8) == 1)\n(priv->site_survey->ss_channel == GET_ROOT(priv)->pmib->dot11RFEntry.dot11channel)\npriv->pshare->offset_2nd_chan == HT_2NDCH_OFFSET_BELOW\npriv->pmib->dot11nConfigEntry.dot11nUse40M = CHANNEL_WIDTH_20;\n!priv->ss_req_ongoing && !GET_ROOT(priv)->ss_req_ongoing\npriv->pmib->dot11nConfigEntry.dot11nComply160M = 0;\ndelay_refill_rxdesc(priv);\n')
  (wifidir/'8192cd_psk.c').write_text('(my_11w != NO_MGMT_FRAME_PROTECTION) && (priv->pmib->dot11Bss.bss_akm_suite & BIT(AKM_PSK_SHA256))\ndec_limit\n&& PEER_PMF_CAP && pstat->isPMF\nunsigned char decrypted_data[256];\nmemcpy(kout, tmp2 + 8, keylen - 8);\nfor (ie_pos = 2U + (unsigned int)decrypted_data[1]; ie_pos + 2U <= plain_len; )\ntoSetKey = 0;\nint is_m3_retry = 0;\nif (!is_m3_retry)\n')
  (wifidir/'8192cd_util.c').write_text('ClearADDRCAMHandler(priv, pstat)\npstat->cmn_info.ra_info.curr_tx_bw <= 2\n')
  (wifidir/'8192cd_tx.c').write_text('if (GET_BR_PORT(priv->dev) && memcmp(priv->br_mac, GET_MY_HWADDR, MACADDRLEN))\n')
  (wifidir/'rtl8197f_linux_compat.h').write_text('/* compat */\n')
  (wifidir/'core/8192cd_core_tx.c').write_text('#if ((LINUX_VERSION_CODE >= KERNEL_VERSION(4,4,140) && LINUX_VERSION_CODE < KERNEL_VERSION(4,5,0)) || LINUX_VERSION_CODE >= KERNEL_VERSION(4,16,0))\nif (skb_cloned(skb) && pskb_expand_head(skb, 0, 0, GFP_ATOMIC))\nbr_port->br->dev->dev_addr\nif (!priv->pmib->ethBrExtInfo.nat25_disable || GET_BR_PORT(priv->dev))\n')
  (wifidir/'8192cd_cfg.h').write_text('#if (!defined(CONFIG_RTL8192CD_LINUX6_BUS) || (LINUX_VERSION_CODE < KERNEL_VERSION(5, 0, 0)))\n#define _INCLUDE_PROC_FS_\n#endif\n#ifdef CONFIG_RTL_SHRINK_MEMORY_SIZE\n#define NUM_TX_DESC         256\n#define MAX_RX_BUF_LEN      2600\n#endif\n')
  (wifidir/'8192cd_osdep.c').write_text('GET_CHIP_VER(priv) == VERSION_8814B\n!defined(CONFIG_RTL8192CD_LINUX6_BUS)\n__raw_readl((void __iomem *)0xB8003000UL) | BIT(29)\n(void)REG32(0xB8000064);\nSET_NETDEV_DEV(dev, priv->pshare->linux_dev);\nu2Byte HIQ_En = 0;\nPrepareTXBDHandler(priv) == RT_STATUS_FAILURE\ndesc_dma_buf_virt_amsdu\ndot11RsnIE.rsnielen = 0;\nif (IS_ROOT_INTERFACE(priv) && GET_VXD_PRIV(priv))\ndot118021xAlgrthm = 0;\nnetif_carrier_on(dev);\nnetif_carrier_off(dev);\nuse_vxd_diff_mac = 1;\nskb_queue_purge(&priv->pshare->linux6_rx_delivery);\nRTL_W8(TXPAUSE, RTL_R8(TXPAUSE) & ~STOP_BCN);\nretry_phw->rx_infoL\nfor (i = 0; i < ADDR_CAM_ENTRY_NUM; i++)\n(GET_CHIP_VER(priv) == VERSION_8814B)) && (errorFlag == 0xffff0000)\nif (IS_ROOT_INTERFACE(priv) || !priv->pshare->use_vxd_diff_mac)\nCLEAR_ADDR_CAM_USED(priv, priv->interface_addrcam_entry);\nClearADDRCAMHandler(priv, sta);\nGET_VXD_PRIV(priv)->interface_addrcam_entry = -1;\npriv->pvap_priv[idx]->interface_addrcam_entry = -1;\n')
  (wifidir/'8192cd_comapi.c').write_text('#include <linux/vmalloc.h>\nstruct iw_statistics *rtl8192cd_get_wireless_stats(struct net_device *net_dev) { return NULL; }\nint rtl_giwname(struct net_device *dev, struct iw_request_info *info, union iwreq_data *wrqu, char *extra) { return 0; }\nint rtl_giwtxpow(struct net_device *dev, struct iw_request_info *info, union iwreq_data *wrqu, char *extra) { return 0; }\niter++ < NUM_STAT\n(ie_len >= 6)\n(ie_len >= 2)\nvmalloc(MAX_CONFIG_FILE_SIZE)\nvfree(mem_ptr);\nrange->freq[i].i = priv->available_chnl[i];\nVHT_MCS_DATA_RATE\npstat_sta->cmn_info.ra_info.curr_tx_bw <= 2\nuse_sta_rate = 1;\nIW_ENCODE_NOKEY\nerq->length = 16;\nmemset(key, 0, 16);\nWLAN_HDR_A3_LEN + _TIMESTAMP_\nbss_backup\nIW_QUAL_DBM\nif (!priv->site_survey)\nscnprintf(\n')
  (wifidir/'8192cd_ioctl.c').write_text('\t(iw_handler) rtl_giwname,\n\t(iw_handler) rtl_giwtxpow,\n\t.get_wireless_stats = rtl8192cd_get_wireless_stats,\n\tpriv->vap_init_seq >= 0\n\t!priv->site_survey || !IS_DRV_OPEN(priv)\n')
  (wifidir/'8192cd_proc.c').write_text('count ? (sum / (int)count) : 0\nproc_mkdir_mode(dev->name, 0500, NULL)\n"<redacted>"\n#if 0 && defined(RTLWIFINIC_GPIO_CONTROL)\npstat->cmn_info.ra_info.ramask\nchar kbuf[64];\n')
  (wifidir/'WlanHAL/RTL88XX/RTL8814B/Hal8814BCfg.h').write_text('#define TX_HIQ_NUM_8814B                20\n')
  (wifidir/'WlanHAL/RTL88XX/Hal88XXTxDesc.c').write_text('dma_addr_t txbd_dma = coherent_tx ? coherent_bd : 0;\nu4Byte hi0_q = HCI_TX_DMA_QUEUE_HI0_V2;\nREG_HI16Q_TXBD_DESA_L\nrsd0614_amsdu_txbd_dma\nIE0_SET_TX_DESC_DATARATE(IE0_head, 4)\nalloc_desc_bcn_addr\n')
  (wifidir/'WlanHAL/RTL88XX/Hal88XXGen.c').write_text('Adapter->pshare->InterruptMaskExt = _GET_HAL_DATA(Adapter)->IntMask[1];\nREG_P0HI16Q_HI17Q_TXBD_NUM\nHCI_TX_DMA_QUEUE_CMD_V2\ntmp1byte = HAL_RTL_R8(REG_AUTO_LLT_V1) | BIT0;\nis_MAC_v4\nBIT__ADDRCAM_ADDR((camIdx*8)+i)\nHAL_IS_VXD_INTERFACE(Adapter)\nHAL_RTL_R8(REG_SUB_BCN_SPACE)\nHAL_RTL_R8(REG_FWHW_TXQ_CTRL + 2) & ~BIT6\nif (priv->assoc_num <= 1 && IS_DRV_OPEN(priv) && (s4Byte)priv->interface_addrcam_entry < 0)\nAdapter->interface_addrcam_entry = -1;\nAdapter->pvxd_priv->interface_addrcam_entry = -1;\nAdapter->pvap_priv[i]->interface_addrcam_entry = -1;\n')
  (wifidir/'WlanHAL/RTL88XX/RTL8197G/Hal8197GGen.c').write_text('MappingTxQueue88XX;\nCAMProgramEntry88XX_V1;\n')
  (wifidir/'WlanHAL/RTL88XX/Hal88XXFirmware.c').write_text('wait_cnt = 0;\n')
  iwpatch=self.tree/'package/network/utils/iwinfo/patches/999-rsd0614-wext-rtl8192cd-compat.patch'
  iwpatch.parent.mkdir(parents=True,exist_ok=True)
  iwpatch.write_bytes((ROOT/'patches/iwinfo-wext-rsd0614.patch').read_bytes())
  rpcdpatch=self.tree/'package/system/rpcd/patches/999-rsd0614-wext-iwinfo.patch'
  rpcdpatch.parent.mkdir(parents=True,exist_ok=True)
  rpcdpatch.write_bytes((ROOT/'patches/rpcd-iwinfo-wext-rsd0614.patch').read_bytes())
  src=self.linux/'drivers/mtd/spi-nor/spi-nor.c';src.parent.mkdir(parents=True);src.write_text('{ "bh25q64", INFO(0x684017, 0, 65536, 128, 0x2008) },');sheipa=self.linux/'drivers/spi/spi-sheipa.c';sheipa.parent.mkdir(parents=True);sheipa.write_text('spi-sheipa: getdr RFNE timeout\nsheipa_xfer_err = -EIO;\nspi-sheipa: spi_flash_wait_busy TIMEOUT\nsheipa_xfer_err = -EIO;\nspi-sheipa: flash_wait_busy TIMEOUT\nsheipa_xfer_err = -EIO;\nif (clk_div < 28)\n\tclk_div = 28;\nDEFINE_MUTEX(sheipa_xfer_lock)\nwhile (t > 0 && !sheipa_xfer_err)\nif (tmp > 0 && !sheipa_xfer_err)\n');irq=self.linux/'arch/mips/realtek/irq.c';irq.parent.mkdir(parents=True);irq.write_text(hs.IRQ_SAFE_BLOCK+'\n');survey=self.linux/'arch/mips/realtek/rsd0614_survey.c';survey.write_bytes(self.patched_survey);eth=self.linux/'drivers/net/ethernet/rtl819x/rtl819x-eth.c';eth.parent.mkdir(parents=True);eth.write_text('New_swNic_program_regs(false);\nNew_swNic_program_regs(true);\nREG32(MACCTRL1) |= CF_CMAC_CLK_SEL;\niimr &= ~(PKTHDR_DESC_RUNOUT_IE_ALL | MBUF_DESC_RUNOUT_IE_ALL);\nbool is_vg = ((REG32(0xB8000000) & 0xFFFFF000u) == 0x81970000u);\nREG32(0xB8000850) = 0x579fff7fu;\nu32 rx_delay = (p0_rx_delay >= 0) ? ((u32)p0_rx_delay & 7u) : (is_vg ? 7u : 5u);\n(v & ~(0x7Fu << 4)) | (0x48u << 4);\n(v & ~(0x3Fu << 12)) | (1u << 12);\nREG32(RTL819X_SWCORE_BASE + 0x457C) = 0x00fc00ffu;\nREG32(RTL819X_SWCORE_BASE + 0x45C4) = 0x00fc00ffu;\nif (used > 400 && rx == stall_prev_rx)\nif (hang_cnt >= 25)\nbool pressure = runout || used > 400;\nif (skb_is_nonlinear(skb) && skb_linearize(skb))\nif (eth_skb_pad(skb))\nrtl819x_new_desc_active()\nif (of_machine_is_compatible("rockspace,rsd0614"))\n\tfabric_gw_rearm = 0;\nstatic int dp_heartbeat;\nmodule_param(dp_heartbeat, int, 0644);\nelse if (beat && (dp_heartbeat || pc == 1024))\nif (New_swNic_init(rxcnt, txcnt, RTL819X_CLUSTER_SIZE) != 0)\nnetif_carrier_on(dev);\nif (likely(napi_complete_done(napi, rx_done)))\nNew_swNic_txFree()\nget_unaligned_be16(\nrtl8367s_vlan_jack_mask((u16)nicTx.vid)\n');swnic=self.linux/'drivers/net/ethernet/rtl819x/rtl819x_swnic.c';swnic.write_text('struct rtl_new_rx_desc\nstruct rtl_new_tx_desc\nBUILD_BUG_ON(sizeof(struct rtl_new_rx_desc) != 24);\nBUILD_BUG_ON(sizeof(struct rtl_new_tx_desc) != 24);\nbool rtl819x_use_new_desc(void)\nbool rtl819x_new_desc_active(void)\nvoid New_swNic_program_regs(bool post_start)\nTX_PKTHDR_SHORTCUT_LSO\nREG32(DMA_CR1) = (txCnt - 1) * sizeof(struct rtl_new_tx_desc);\nREG32(DMA_CR4) = TX_RING0_TAIL_AWARE;\nNew_swNic_receive_newdesc\nif (len < ETH_HLEN + 4 || len > size_of_cluster)\nif (len < ETH_HLEN + 4 || len > size_of_cluster)\nrxCnt = 0;\nif (!new_desc_active)\nREG32(CPUICR) |= TXFD;\nint New_swNic_txFree(void)\ndma_addr_t dma = tx_ri[txDoneIdx].dma;\n');regs=self.linux/'drivers/net/ethernet/rtl819x/rtl819x_regs.h';regs.write_text('#define CPUQDM0\n#define TX_PKTHDR_SHORTCUT_LSO\n#define CF_RXDESC_OFFSET\n#define CF_TXDESC_OFFSET\n#define MACCTRL1\n#define CF_CMAC_CLK_SEL\n');sw8367=self.linux/'drivers/net/phy/rtl8367b.c';sw8367.parent.mkdir(parents=True);sw8367.write_text('static int rtl8367s_set_max_len_1552(struct rtl8366_smi *smi)\n{\n\trtl8366_smi_rmwr(smi, 0x1200, 0x6000, 0x6000);\n\trtl8366_smi_rmwr(smi, 0x0884, 0x0003, 0x0003);\n\trtl8366_smi_write_reg(smi, 0x088c, 0x0610);\n\trtl8366_smi_write_reg(smi, 0x088d, 0x0610);\n\treturn 0;\n}\nstatic int rtl8367s_clear_stale_vlans(struct rtl8366_smi *smi)\n{\n\treturn 0;\n}\ng_rtl8367s_dirty_4k_vids\nEXPORT_SYMBOL(rtl8367s_vlan_jack_mask);\n(void)rtl8367s_set_max_len_1552(smi);\nerr = rtl8367s_set_max_len_1552(smi);\nerr = rtl8367s_clear_stale_vlans(smi);\nif (!timeout--)\ng_rtl8367s_known\n');pci=self.linux/'arch/mips/pci/pci-realtek.c';pci.parent.mkdir(parents=True);pci.write_text('if ((sr_r32(REALTEK_SR_REG_ID) & 0xFFFFF000u) == 0x81970000u)\n\trealtek_pcie_mdio_write(rpc, 0x08, 0x3101);\nmdelay(290);\nfor (attempt = 1; attempt <= 3; attempt++)\nsr_w32(val & ~BIT(14), REALTEK_SR_CLKMANAGE);\n~(mask << s)\nIS_ERR(rpc->clk)\n');uart=self.linux/'include/uapi/linux/serial_reg.h';uart.parent.mkdir(parents=True);uart.write_bytes(self.serial_reg_bytes);dw=self.linux/'drivers/tty/serial/8250/8250_dw.c';dw.parent.mkdir(parents=True);dw.write_bytes(self.patched_dw8250);self.log=self.root/'build.log';self.log.write_text('BOARD="RSD0614" SUBTARGET="rtl8197f"\n')
 def tearDown(self):self.tmp.cleanup()
 def test_export_only_records_fixture_not_boot_success(self):
  from export_build_evidence import export;export(self.tree,self.out,self.log);manifest=json.loads((self.out/'kernel-evidence/manifest.json').read_text());self.assertEqual(len(manifest['files']),21);self.assertEqual(manifest['loader_board_values'],['RSD0614']);self.assertEqual(manifest['kmod_symbol_audit']['rtl8192cd_missing_symbols'],[]);self.assertEqual(manifest['kmod_symbol_audit']['rtl8192cd_undef_symbol_count'],2);self.assertTrue(manifest['kmod_symbol_audit']['rtl8192cd_has_proc_init']);self.assertTrue(manifest['kmod_symbol_audit']['rtl8192cd_has_giwname']);self.assertTrue(manifest['kmod_symbol_audit']['rtl8192cd_has_giwtxpow']);self.assertTrue(manifest['kmod_symbol_audit']['rtl8192cd_has_wstats']);self.assertTrue(manifest['kmod_symbol_audit']['rtl8192cd_has_nat25']);self.assertTrue(manifest['kmod_symbol_audit']['rtl8192cd_has_sta_notify'])
 def test_export_records_provenance(self):
  from export_build_evidence import export;export(self.tree,self.out,self.log,port_fingerprint='a'*64,project_commit='b'*40,builder_image_id='sha256:'+'c'*64);manifest=json.loads((self.out/'kernel-evidence/manifest.json').read_text());self.assertEqual(manifest['provenance'],{'port_input_fingerprint':'a'*64,'project_commit':'b'*40,'builder_image_id':'sha256:'+'c'*64})
 def test_wrong_board_rejected(self):
  from export_build_evidence import export;self.log.write_text('BOARD="ACTIONRF1200" SUBTARGET="rtl8197f"\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_board_log_rejected(self):
  from export_build_evidence import export;self.log.write_text('no loader evidence')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_driver_survived_config_rejected(self):
  from export_build_evidence import export
  with (self.linux/'.config').open('a') as f:f.write('CONFIG_RTL8197F_WMAC=y\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_spi_patch_rejected(self):
  from export_build_evidence import export;(self.linux/'drivers/mtd/spi-nor/spi-nor.c').write_text('not patched')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_newdesc_swnic_rejected(self):
  from export_build_evidence import export
  p=self.linux/'drivers/net/ethernet/rtl819x/rtl819x_swnic.c';p.write_text(p.read_text().replace('TX_PKTHDR_SHORTCUT_LSO',''))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_rpcd_patch_or_single_runt_guard_rejected(self):
  from export_build_evidence import export
  sn=self.linux/'drivers/net/ethernet/rtl819x/rtl819x_swnic.c';sn_orig=sn.read_text()
  sn.write_text(sn_orig.replace('if (len < ETH_HLEN + 4 || len > size_of_cluster)','',1))
  with self.assertRaisesRegex(ValueError,'BOTH newdesc and legacy'):export(self.tree,self.out,self.log)
  sn.write_text(sn_orig)
  (self.tree/'package/system/rpcd/patches/999-rsd0614-wext-iwinfo.patch').unlink()
  with self.assertRaisesRegex(ValueError,'rpcd wext iwinfo patch'):export(self.tree,self.out,self.log)
 def test_unbounded_spi_sheipa_rejected(self):
  from export_build_evidence import export
  p=self.linux/'drivers/spi/spi-sheipa.c';p.write_text(p.read_text()+'\nwhile (1) {}\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_omnibus_survey_source_rejected(self):
  from export_build_evidence import export;(self.linux/'arch/mips/realtek/rsd0614_survey.c').unlink()
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_survey_unbounded_loop_or_missing_ltssm_guard_rejected(self):
  from export_build_evidence import export
  p=self.linux/'arch/mips/realtek/rsd0614_survey.c';orig=p.read_text()
  p.write_text(orig+'\n/* while (1) */\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
  p.write_text(orig.replace('if ((ltssm & 0x1fU) == 0x11U)','if (1)'))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_modified_generic_serial_reg_rejected(self):
  from export_build_evidence import export;(self.linux/'include/uapi/linux/serial_reg.h').write_text('#define UART_RX 9\n#define UART_TX 9\n#define UART_IIR_ID 0x0e\n#define UART_LCR_WLEN7 0x00\n#define UART_LCR_WLEN8 0x01\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_base_0004_uart_semantics_rejected(self):
  from export_build_evidence import export;(self.linux/'drivers/tty/serial/8250/8250_dw.c').write_text('generic dw8250 only')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_dw8250_busy_recovery_rejected(self):
  from export_build_evidence import export;(self.linux/'drivers/tty/serial/8250/8250_dw.c').write_text('of_device_is_compatible(np, "realtek,rtl8197f-uart")\ndata->tx_reg = 9;\ndata->rx_reg = 9;\ndata->adjlcr = true;\nvalue -= 2;\np->type = PORT_16550A;\ndata->skip_autocfg = true;\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_uart_irq_cause_diagnostic_rejected(self):
  from export_build_evidence import export
  p=self.linux/'drivers/tty/serial/8250/8250_dw.c';p.write_text(p.read_text().replace('static void rtl8197f_diag_irq(','static void removed_diag_irq('))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_rtl8197f_divisor_callbacks_rejected(self):
  from export_build_evidence import export
  p=self.linux/'drivers/tty/serial/8250/8250_dw.c';p.write_text(p.read_text().replace('up->dl_read = rtl8197f_dl_read;',''))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_soc_id_dispatch_rejected(self):
  from export_build_evidence import export
  p=self.linux/'drivers/tty/serial/8250/8250_dw.c';p.write_text(p.read_text().replace('bool is_non_vg = ((soc_id & 0xFFFFF000U) == 0x8197F000U);',''))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_prewrite_lcr_translation_rejected(self):
  from export_build_evidence import export
  p=self.linux/'drivers/tty/serial/8250/8250_dw.c';p.write_text(p.read_text().replace('value = rtl8197f_translate_lcr(d, value);','',1))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_stale_flags_clobber_rejected(self):
  from export_build_evidence import export
  p=self.linux/'drivers/tty/serial/8250/8250_dw.c';p.write_text(p.read_text()+'\np->flags = UPF_SKIP_TEST| UPF_FIXED_TYPE;\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_stale_whole_value_lcr_adjustment_rejected(self):
  from export_build_evidence import export
  self.assertNotIn("'value -= 2;'",(ROOT/'export_build_evidence.py').read_text())
  p=self.linux/'drivers/tty/serial/8250/8250_dw.c';p.write_text(p.read_text()+'\nif(value == UART_LCR_WLEN7 || value == UART_LCR_WLEN8){}\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_stale_adjlcr_diag_guard_rejected(self):
  from export_build_evidence import export
  p=self.linux/'drivers/tty/serial/8250/8250_dw.c';p.write_text(p.read_text()+'\nif (!d->adjlcr || d->diag_dumped) return;\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_irq_hardening_rejected(self):
  from export_build_evidence import export;(self.linux/'arch/mips/realtek/irq.c').write_text(hs.IRQ_UNSAFE_BLOCK+'\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_v576_k13_k18_w8_w9_d1_d2_d4_regressions_rejected(self):
  from export_build_evidence import export
  irq=self.linux/'arch/mips/realtek/irq.c';irq_orig=irq.read_text()
  irq.write_text(irq_orig+'\nic_w32(mips_chip_irqs, REALTEK_IC_REG_STATUS);\n')
  with self.assertRaisesRegex(ValueError,'K13'):export(self.tree,self.out,self.log)
  irq.write_text(irq_orig)
  sh=self.linux/'drivers/spi/spi-sheipa.c';sh_orig=sh.read_text()
  sh.write_text(sh_orig.replace('sheipa_xfer_err = -EIO;','',1))
  with self.assertRaisesRegex(ValueError,'sheipa_xfer_err = -EIO'):export(self.tree,self.out,self.log)
  sh.write_text(sh_orig)
  wifidir=self.linux.parent/'rtl8192cd-rsd0614'
  for rel,tok,err_re in (
   ('8812_hw.c','(priv->pmib->dot11DFSEntry.CAC_enable) &&','DFS CSA TXPAUSE'),
   ('8192cd_security.c','if (pmib->dot11GroupKeysTable.keyInCam)','keyInCam'),
   ('WlanHAL/RTL88XX/Hal88XXIsr.c','pHalData->IntArray[8] = 0;','IntArray'),
   ('8192cd_osdep.c','GET_VXD_PRIV(priv)->interface_addrcam_entry = -1;','ADDR_CAM'),
   ('8192cd_psk.c','if (!is_m3_retry)','KRACK-PN'),
   ('8192cd_br_ext.c','if (opt_len == 0 || opt_len > (unsigned int)len)','scan_tlv'),
  ):
   f=wifidir/rel;orig=f.read_text()
   f.write_text(orig.replace(tok,''))
   with self.assertRaisesRegex(ValueError,err_re):export(self.tree,self.out,self.log)
   f.write_text(orig)
 def test_missing_m3_wifi_module_or_mtd_write_rejected(self):
  from export_build_evidence import export
  p=self.linux.parent/'rtl8192cd-rsd0614/linux6/rtl8192cd_board.c';orig=p.read_text()
  p.write_text(orig+'\nmtd_write(mtd, 0, 1, &retlen, buf);\n')
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
  p.write_text(orig);(self.linux.parent/'rtl8192cd-rsd0614/rtl8192cd.ko').unlink()
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_unresolved_kmod_symbol_sk_pacing_rejected(self):
  from export_build_evidence import export
  (self.linux.parent/'rtl8192cd-rsd0614/rtl8192cd.ko').write_bytes(make_elf32_le_mips_ko(('printk','sk_pacing_shift_update')))
  with self.assertRaisesRegex(ValueError,'sk_pacing_shift_update'):export(self.tree,self.out,self.log)
 def test_oversized_kmod_bss_non_gpl_or_truncated_elf_rejected(self):
  from export_build_evidence import export
  ko=self.linux.parent/'rtl8192cd-rsd0614/rtl8192cd.ko'
  ko.write_bytes(make_elf32_le_mips_ko(bss_size=2*1024*1024))
  with self.assertRaisesRegex(ValueError,r'\.bss too large'):export(self.tree,self.out,self.log)
  ko.write_bytes(make_elf32_le_mips_ko(license_str='Proprietary'))
  with self.assertRaisesRegex(ValueError,'GPL'):export(self.tree,self.out,self.log)
  ko.write_bytes(b'\x7fELF'+bytes(16))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_wmac_probe_gimr_unmask_rejected(self):
  from export_build_evidence import export
  p=self.linux.parent/'rtl8192cd-rsd0614/linux6/rtl8197f_soc.c'
  p.write_text(p.read_text()+'\n__raw_writel(v | BIT(29), 0xB8003000);\n')
  with self.assertRaisesRegex(ValueError,'must not unmask'):export(self.tree,self.out,self.log)
 def test_missing_pcie_retry_or_dp_heartbeat_rejected(self):
  from export_build_evidence import export
  p=self.linux/'arch/mips/pci/pci-realtek.c';orig=p.read_text()
  p.write_text(orig.replace('for (attempt = 1; attempt <= 3; attempt++)',''))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
  p.write_text(orig)
  e=self.linux/'drivers/net/ethernet/rtl819x/rtl819x-eth.c'
  e.write_text(e.read_text().replace('static int dp_heartbeat;',''))
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
 def test_missing_8367s_maxlen_or_proc_init_or_cpuicr_clobber_rejected(self):
  from export_build_evidence import export
  sw=self.linux/'drivers/net/phy/rtl8367b.c';sw_orig=sw.read_text()
  sw.write_text(sw_orig.replace('0x088c, 0x0610','0x088c, 0x05f2'))
  with self.assertRaisesRegex(ValueError,'0x088c, 0x0610'):export(self.tree,self.out,self.log)
  sw.write_text(sw_orig.replace('err = rtl8367s_clear_stale_vlans(smi);',''))
  with self.assertRaisesRegex(ValueError,'rtl8367s_clear_stale_vlans'):export(self.tree,self.out,self.log)
  sw.write_text(sw_orig)
  sn=self.linux/'drivers/net/ethernet/rtl819x/rtl819x_swnic.c';sn_orig=sn.read_text()
  sn.write_text(sn_orig+'\nREG32(CPUICR) = REG32(CPUICR) & ~(1u << 29);\n')
  with self.assertRaisesRegex(ValueError,'BUSBURST_128WORDS'):export(self.tree,self.out,self.log)
  sn.write_text(sn_orig)
  ko=self.linux.parent/'rtl8192cd-rsd0614/rtl8192cd.ko'
  ko.write_bytes(make_elf32_le_mips_ko(defined_syms=('rtl_giwname','rtl_giwtxpow')))
  with self.assertRaisesRegex(ValueError,'rtl8192cd_proc_init'):export(self.tree,self.out,self.log)
  ko.write_bytes(make_elf32_le_mips_ko(defined_syms=('rtl8192cd_proc_init','rtl_giwname')))
  with self.assertRaisesRegex(ValueError,'rtl_giwtxpow'):export(self.tree,self.out,self.log)
  ko.write_bytes(make_elf32_le_mips_ko())
 def test_missing_required_elf_rejected(self):
  from export_build_evidence import export;(self.linux.parent/'vmlinux-initramfs.elf').unlink()
  with self.assertRaises(ValueError):export(self.tree,self.out,self.log)
if __name__=='__main__':unittest.main(verbosity=2)
