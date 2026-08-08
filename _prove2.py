#!/usr/bin/env python3
"""硬证据: 直达命令行"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

# 1. tun163 计数器
print("[1] tun163 bytes")
print(d("cat /sys/class/net/tun163/statistics/rx_bytes 2>/dev/null; echo -n ' RX / '; cat /sys/class/net/tun163/statistics/tx_bytes 2>/dev/null; echo ' TX'"))

print("\n[2] tun164 bytes")
print(d("cat /sys/class/net/tun164/statistics/rx_bytes 2>/dev/null; echo -n ' RX / '; cat /sys/class/net/tun164/statistics/tx_bytes 2>/dev/null; echo ' TX'"))

# 2. iptables MARK 计数
print("\n[3] iptables MARK 命中")
print(d("iptables-legacy -t mangle -L PREROUTING -n -v 2>/dev/null | grep -E 'MARK'"))

# 3. 中继连接数
print("\n[4] 中继连接")
print(d("ss -tnp 2>/dev/null | grep qemu | grep -v 127.0.0.1 | grep -v 192.168 | wc -l"))

# 4. 最新 marker 增长 (等3秒两次取样)
print("\n[5] tun163 3秒增量:")
a = int(d("cat /sys/class/net/tun163/statistics/tx_bytes 2>/dev/null || echo 0"))
import time; time.sleep(3)
b = int(d("cat /sys/class/net/tun163/statistics/tx_bytes 2>/dev/null || echo 0"))
print(f"  TX: {a} -> {b} (delta={b-a})")

print("\n[6] tun164 3秒增量:")
a = int(d("cat /sys/class/net/tun164/statistics/tx_bytes 2>/dev/null || echo 0"))
time.sleep(3)
b = int(d("cat /sys/class/net/tun164/statistics/tx_bytes 2>/dev/null || echo 0"))
print(f"  TX: {a} -> {b} (delta={b-a})")

ssh.close()
