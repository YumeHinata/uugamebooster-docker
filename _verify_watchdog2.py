#!/usr/bin/env python3
"""验证泛化 TUN watchdog — 第二轮"""
import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def d(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

print("=== TUN devices ===")
print(d("ip -br link show type tun 2>/dev/null"))

print("\n=== tun163 full ===")
print(d("ip addr show tun163 2>/dev/null"))

print("\n=== tun164 ===")
out = d("ip addr show tun164 2>/dev/null")
print(out if out else "(not found)")

print("\n=== utun ===")
out = d("ip addr show utun 2>/dev/null")
print(out if out else "(not found)")

print("\n=== table 163 ===")
print(d("ip route show table 163 2>/dev/null"))

print("\n=== table 164 ===")
print(d("ip route show table 164 2>/dev/null"))

print("\n=== dmesg | tail TUN ===")
stdin, stdout, stderr = ssh.exec_command("dmesg | grep -E 'tun|utun' | tail -5", timeout=15)
print(stdout.read().decode(errors='replace').strip())

ssh.close()
