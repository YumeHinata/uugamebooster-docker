#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Check MITM disconnections + full system state"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def docker(cmd):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=15)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    return out, err

# 1. MITM log analysis — disconnection patterns
print("=" * 70)
print("1. MITM LOG — TCP disconnect / TLS reconnect events")
print("=" * 70)
out, _ = docker("grep -n -i 'disconnect\|断开\|Network is down\|Connection.*close\|reconnect\|TLS handshake\|ERROR\|WARNING\|FATAL' /tmp/mitm_monitor.log 2>/dev/null | tail -50")
if out:
    for line in out.split('\n'):
        print(f"  {line}")
else:
    print("  [No MITM log found or log empty]")

# 2. MITM log — timestamps of all events to see pattern
print("\n" + "=" * 70)
print("2. MITM LOG — recent lines (last 30)")
print("=" * 70)
out, _ = docker("tail -30 /tmp/mitm_monitor.log 2>/dev/null")
if out:
    for line in out.split('\n'):
        print(f"  {line}")
else:
    print("  [empty]")

# 3. uuplugin stderr
print("\n" + "=" * 70)
print("3. UUPLUGIN STDERR (all lines)")
print("=" * 70)
out, _ = docker("cat /tmp/uuplugin_stderr.log 2>/dev/null")
if out:
    for line in out.split('\n'):
        print(f"  {line}")
else:
    print("  [empty]")

# 4. Check for register / re-register events  
print("\n" + "=" * 70)
print("4. REGISTRATION EVENTS")
print("=" * 70)
out, _ = docker("grep -n -i 'register\|regis\|auth\|login\|token\|device_info\|h3c_info\|SN\|plugin.*online\|plugin.*offline' /tmp/mitm_monitor.log 2>/dev/null | tail -30")
if out:
    for line in out.split('\n'):
        print(f"  {line}")
else:
    print("  [none]")

# 5. NFT state — any device tables now?
print("\n" + "=" * 70)
print("5. NFT TABLES (XU_ACC only)")
print("=" * 70)
out, _ = docker("nft list tables 2>&1 | grep XU_ACC")
if out:
    for line in out.split('\n'):
        print(f"  {line}")
else:
    print("  [none]")

# 6. Check XU_ACC rules
print("\n" + "=" * 70)
print("6. NFT XU_ACC_MAIN_nat (rules)")
print("=" * 70)
out, _ = docker("nft list table ip XU_ACC_MAIN_nat 2>&1")
print(f"  {out[:600]}")

# 7. iptables full NAT
print("\n" + "=" * 70)
print("7. IPTABLES NAT (all)")
print("=" * 70)
out, _ = docker("iptables -t nat -L -n 2>&1")
print(f"  {out[:800]}")

# 8. TUN163 status
print("\n" + "=" * 70)
print("8. TUN163 traffic + status")
print("=" * 70)
out, _ = docker("cat /proc/net/dev | grep tun163; echo '---'; ip link show tun163 2>&1")
print(f"  {out}")

# 9. conntrack — any accelerated connections?
print("\n" + "=" * 70)
print("9. CONNTRACK (mark != 0)")
print("=" * 70)
out, _ = docker("conntrack -L 2>&1 | grep -v 'mark=0 ' | head -20")
if out:
    for line in out.split('\n'):
        print(f"  {line}")
else:
    print("  [No marked connections]")

# 10. Process tree
print("\n" + "=" * 70)
print("10. PROCESSES")
print("=" * 70)
out, _ = docker("ps aux 2>&1")
for line in out.split('\n')[:15]:
    print(f"  {line}")

# 11. Docker logs tail
print("\n" + "=" * 70)
print("11. DOCKER LOGS (last 20 lines)")
print("=" * 70)
stdin, stdout, stderr = ssh.exec_command("docker logs nx30pro-qemu --tail 20 2>&1", timeout=10)
out = stdout.read().decode().strip()
for line in out.split('\n'):
    print(f"  {line}")

ssh.close()
print("\n=== Done ===")
