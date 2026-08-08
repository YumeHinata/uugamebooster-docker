#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证新方案：tun163 由 uuplugin 创建，watchdog 补地址"""
import paramiko, sys, io, time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def docker(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode('utf-8', errors='replace').strip(), stderr.read().decode('utf-8', errors='replace').strip()

print("等待 40 秒让 uuplugin 初始化...")
time.sleep(40)

# 1. 进程状态
print("\n" + "=" * 60)
print("1. 进程状态")
print("=" * 60)
out, _ = docker("ps aux 2>/dev/null | grep -E 'uuplugin|guardian|qemu' | grep -v grep")
print(out[:2000])

# 2. TUN 设备 — 关键！
print("\n" + "=" * 60)
print("2. TUN 设备状态（关键！看谁创建了 tun163）")
print("=" * 60)
out, _ = docker("ip -d link show tun163 2>/dev/null; echo '==='; ip -d link show utun 2>/dev/null || echo '(no utun)'")
print(out[:2000])
out, _ = docker("ip link show 2>/dev/null | grep -E 'tun163|utun|state'")
print(out[:1000])

# 3. tun163 地址
print("\n" + "=" * 60)
print("3. tun163 地址")
print("=" * 60)
out, _ = docker("ip addr show tun163 2>/dev/null || echo '(tun163 not found)'")
print(out[:1000])

# 4. table 179 路由 linkdown 统计
print("\n" + "=" * 60)
print("4. table 179 路由状态")
print("=" * 60)
out, _ = docker("ip route show table 179 2>/dev/null | head -10; echo '---'; ip route show table 179 2>/dev/null | grep -c 'linkdown' 2>/dev/null || echo '0 linkdown'")
print(out[:2000])

# 5. table 163
print("\n" + "=" * 60)
print("5. table 163 默认路由")
print("=" * 60)
out, _ = docker("ip route show table 163 2>/dev/null")
print(out[:1000])

# 6. MITM 连接状态
print("\n" + "=" * 60)
print("6. MITM 最近的连接事件")
print("=" * 60)
out, _ = docker("grep -E 'Connection #|closed|\\[*\\]|Register|Device \\(0x' /tmp/mitm_monitor.log 2>/dev/null | tail -20")
print(out[:5000])

# 7. stderr
print("\n" + "=" * 60)
print("7. stderr 日志")
print("=" * 60)
out, _ = docker("cat /tmp/uuplugin_stderr.log 2>/dev/null")
print(out[:3000])

# 8. XU_ACC nft tables
print("\n" + "=" * 60)
print("8. XU_ACC nft 表")
print("=" * 60)
out, _ = docker("nft list table ip XU_ACC_MAIN_nat 2>/dev/null | head -10")
print(out[:2000])

# 9. natflushd
print("\n" + "=" * 60)
print("9. natflushd 状态")
print("=" * 60)
out, _ = docker("cat /tmp/natflushd.log 2>/dev/null | tail -10")
print(out[:2000])

# 10. uuplugin 的 TCP 连接
print("\n" + "=" * 60)
print("10. uuplugin TCP 连接")
print("=" * 60)
out, _ = docker("ss -tnp 2>/dev/null | grep -E 'qemu|uuplugin|16000' | head -10")
print(out[:2000])

ssh.close()
print("\n\n=== 验证完成 ===")
