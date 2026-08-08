#!/usr/bin/env python3
"""检查 NS 加速是否真的关了"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

print("=== ip rule (220=NS) ===")
out = d("ip rule show | grep 220")
print(out if out else "(none — 已清除)")

print("\n=== iptables mangle (220) ===")
out = d("iptables-legacy -t mangle -L PREROUTING -n -v 2>/dev/null | grep 220")
print(out if out else "(none — 已清除)")

print("\n=== iptables nat (220) ===")
out = d("iptables-legacy -t nat -L PREROUTING -n -v 2>/dev/null | grep 220")
print(out if out else "(none — 已清除)")

print("\n=== tun164 状态 ===")
tun = d("ip -br link show tun164 2>/dev/null")
print(tun if tun else "(none)")

print("\n=== table 180 (NS 游戏路由) ===")
n = d("ip route show table 180 2>/dev/null | wc -l")
print(f"routes: {n}")

print("\n=== table 164 (NS fwmark) ===")
print(d("ip route show table 164 2>/dev/null"))

print("\n=== NS conntrack (最近5条) ===")
out = d("conntrack -L -s 192.168.0.220 2>/dev/null | head -5")
print(out if out else "(no connections)")

ssh.close()
