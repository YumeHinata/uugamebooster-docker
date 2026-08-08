#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全面诊断：不猜，全量采集所有数据。
目标：理解 uuplugin 到底在做什么，为什么 compile:0，为什么连接断开。
"""
import paramiko
import time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def docker(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu {cmd}", timeout=timeout)
    out = stdout.read().decode(errors='replace').strip()
    err = stderr.read().decode(errors='replace').strip()
    return out, err

def docker_sh(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    out = stdout.read().decode(errors='replace').strip()
    err = stderr.read().decode(errors='replace').strip()
    return out, err

SECTION = 0
def sec(title):
    global SECTION
    SECTION += 1
    print(f"\n{'#' * 70}")
    print(f"# {SECTION}. {title}")
    print(f"{'#' * 70}")

# ── 0. 容器是否在跑 ──
sec("容器存活状态")
print(docker("echo 'CONTAINER_OK' 2>&1")[0])

# ── 1. 进程树 ──
sec("进程树（ps aux 全量）")
print(docker("ps aux 2>&1")[0][:4000])

# ── 2. uuplugin stderr 全量 ──
sec("uuplugin stderr 全量")
out, err = docker("cat /tmp/uuplugin_stderr.log 2>&1")
content = (out or '') + '\n' + (err or '')
print(content[:8000])
total_lines = len(content.split('\n'))
print(f"\n[INFO] stderr log total lines: ~{total_lines}")

# ── 3. MITM monitor log 全量 ──
sec("MITM monitor log 全量")
out, err = docker("cat /tmp/mitm_monitor.log 2>&1")
print((out or '')[:10000])

# ── 4. MITM frames log 全量 ──
sec("MITM frames log 全量（协议细节）")
out, err = docker("cat /tmp/mitm_frames.log 2>&1")
print((out or '')[:10000])

# ── 5. natflushd log 全量 ──
sec("natflushd log 全量")
print(docker("cat /tmp/natflushd.log 2>&1")[0][:5000])

# ── 6. conntrack wrapper log ──
sec("conntrack wrapper log")
print(docker("cat /tmp/conntrack_wrapper.log 2>&1")[0][:5000] or "(empty)")

# ── 7. uuclearnat log ──
sec("uuclearnat log")
print(docker("cat /tmp/uuclearnat.log 2>&1")[0][:5000] or "(not found)")

# ── 8. nft 全量状态 ──
sec("nft tables 全量")
print(docker("nft list tables 2>&1")[0][:3000])

sec("nft XU_ACC_MAIN_nat (ip) 全量")
print(docker("nft list table ip XU_ACC_MAIN_nat 2>&1")[0][:5000])

sec("nft XU_ACC_MAIN_mangle (ip) 全量")
print(docker("nft list table ip XU_ACC_MAIN_mangle 2>&1")[0][:5000])

sec("nft XU_ACC_MAIN_filter (ip) 全量")
print(docker("nft list table ip XU_ACC_MAIN_filter 2>&1")[0][:5000])

sec("nft XU_ACC_DEVICE tables (如果有)")
print(docker("nft list tables 2>&1 | grep XU_ACC_DEVICE || echo '(none found)'")[0])

# ── 9. iptables 全量 ──
sec("iptables NAT 全量")
print(docker("iptables -t nat -L -n -v 2>&1")[0][:5000])

sec("iptables MANGLE 全量")
print(docker("iptables -t mangle -L -n -v 2>&1")[0][:5000])

sec("iptables FILTER 全量")
print(docker("iptables -t filter -L -n -v 2>&1")[0][:5000])

# ── 10. ip link / addr / rule / route 全量 ──
sec("ip link show (关键接口)")
print(docker("ip link show 2>&1 | grep -E 'tun163|tun164|br-lan|WAN1|eth|lo:'")[0][:2000])

sec("ip addr show")
print(docker("ip addr show 2>&1")[0][:3000])

sec("ip rule show")
print(docker("ip rule show 2>&1")[0][:3000])

sec("ip route show table 163")
print(docker("ip route show table 163 2>&1")[0][:2000])

sec("ip route show table 164")
print(docker("ip route show table 164 2>&1")[0][:2000])

sec("ip route show table all (关键)")
print(docker("ip route show table all 2>&1 | grep -E 'tun163|163|164|XU|default' | head -20")[0][:3000])

# ── 11. TUN 设备详细 ──
sec("TUN163 详细状态 (ip -s -d link show tun163)")
print(docker("ip -s -d link show tun163 2>&1")[0][:2000])

sec("TUN163 /proc/net/dev 统计")
print(docker("cat /proc/net/dev 2>&1 | grep -E 'tun163|tun164'")[0])

# ── 12. conntrack 连接 ──
sec("conntrack 加速连接")
print(docker("conntrack -L 2>&1 | head -30")[0][:5000])

# ── 13. 文件系统检查 ──
sec("关键文件检查")
print(docker_sh("ls -la /usr/sbin/nft /usr/sbin/iptables /usr/sbin/xtables-nft-multi /usr/sbin/iptables.hostwrap /usr/sbin/conntrack /usr/sbin/conntrack.real 2>&1")[0])
print(docker_sh("ls -la /opt/uu/bin/ 2>&1")[0])
print(docker_sh("ls -la /dev/natflushdev /dev/net/tun 2>&1")[0])

# ── 14. 宿主机 nft 规则 ──
sec("宿主机 nft tables")
stdin, stdout, stderr = ssh.exec_command("nft list tables 2>&1", timeout=10)
print(stdout.read().decode(errors='replace').strip()[:3000])

sec("宿主机 XU_ACC tables")
stdin, stdout, stderr = ssh.exec_command("nft list table ip XU_ACC_MAIN_nat 2>&1", timeout=10)
print(stdout.read().decode(errors='replace').strip()[:3000])

# ── 15. 日志中搜索关键模式 ──
sec("stderr 中所有 FATAL/WARN/ERROR")
print(docker("grep -iE 'fatal|warn|error|fail|timeout' /tmp/uuplugin_stderr.log 2>&1 | head -40")[0][:4000] or "(none)")

sec("stderr 中 acc_ctl 相关")
print(docker("grep -i 'acc_ctl\|compile\|switch' /tmp/uuplugin_stderr.log 2>&1 | head -20")[0][:3000] or "(none)")

sec("stderr 中 tun 相关")
print(docker("grep -i 'tun\|dev.*open\|NO-CARRIER' /tmp/uuplugin_stderr.log 2>&1 | head -20")[0][:3000] or "(none)")

sec("stderr 中 register 相关")
print(docker("grep -iE 'register|regist|login|bound|activate|cert' /tmp/uuplugin_stderr.log 2>&1 | head -30")[0][:4000] or "(none)")

sec("stderr 中 connect 相关")
print(docker("grep -iE 'connect|socket|tcp|tls|peer.*close' /tmp/uuplugin_stderr.log 2>&1 | head -30")[0][:4000] or "(none)")

ssh.close()
print("\n\n=== 全面诊断完成 ===")
