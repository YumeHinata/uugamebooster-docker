#!/usr/bin/env python
"""Verify uuplugin container health after deployment."""
import paramiko, time

host = '192.168.0.1'
user = 'root'
pwd = 'HADESsamlechen12'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, username=user, password=pwd, timeout=30)

def run(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode()
    err = stderr.read().decode()
    return out.strip(), err.strip()

def check(title, cmd):
    out, err = run(cmd)
    print(f'\n=== {title} ===')
    if out: print(out)
    if err: print(f'[stderr]: {err[:500]}')

# 1. Container status
check("1. Container Status", "docker ps | grep nx30pro")

# 2. Container startup logs (last 40 lines)
check("2. Container Startup Logs", "docker logs nx30pro-qemu 2>&1 | tail -40")

# 3. Check uuplugin process (via QEMU)
check("3. uuplugin Process", "docker exec nx30pro-qemu ps aux 2>&1 | grep -E 'uuplugin|qemu|guardian|natflush|mitm'")

# 4. Check iptables rules (should be in nft backend now)
check("4. iptables Rules (nft backend)", "docker exec nx30pro-qemu sh -c 'xtables-nft-multi -t nat -L -n 2>&1 | head -20; echo ---; xtables-nft-multi -t mangle -L -n 2>&1 | head -20'")

# 5. Check nftables tables (XU_ACC_*)
check("5. nftables Tables", "docker exec nx30pro-qemu sh -c 'nft list tables 2>&1; echo ---; nft list table ip XU_ACC_MAIN_mangle 2>&1 | head -30'")

# 6. Check tun163 status
check("6. TUN163 Interface", "docker exec nx30pro-qemu sh -c 'ip link show tun163 2>&1; echo ---; ip addr show tun163 2>&1; echo ---; ip rule show | grep -E \"163|179\" 2>&1'")

# 7. Check br_netfilter sysctl
check("7. br_netfilter sysctl", "docker exec nx30pro-qemu sh -c 'cat /proc/sys/net/bridge/bridge-nf-call-iptables 2>&1; cat /proc/sys/net/bridge/bridge-nf-call-ip6tables 2>&1'")

# 8. Check nft wrapper log (for any SIGSEGV)
check("8. nft Wrapper Log", "docker exec nx30pro-qemu sh -c 'tail -20 /tmp/nft_wrap.log 2>&1'")

# 9. Check iptables wrapper log
check("9. iptables Wrapper Log", "docker exec nx30pro-qemu sh -c 'tail -20 /tmp/iptables_wrap.log 2>&1'")

# 10. Check MITM monitor log
check("10. MITM Monitor Log", "docker exec nx30pro-qemu sh -c 'tail -30 /tmp/mitm_monitor.log 2>&1'")

# 11. Check natflushd log
check("11. natflushd Log", "docker exec nx30pro-qemu sh -c 'tail -10 /tmp/natflushd.log 2>&1'")

# 12. Check uuplugin stderr for errors
check("12. uuplugin stderr", "docker exec nx30pro-qemu sh -c 'cat /tmp/uuplugin_stderr.log 2>&1 | tail -20'")

# 13. Check route tables
check("13. Route Tables", "docker exec nx30pro-qemu sh -c 'ip route show table 163 2>&1; echo ---; ip route show table 164 2>&1'")

ssh.close()
print('\n=== Verification Complete ===')
