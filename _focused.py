#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Focused: why no TUN open? why compile:0? what is the connection lifecycle?"""
import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def docker(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    return stdout.read().decode(errors='replace').strip()

# 1. MITM - extract message types with timestamps (complete timeline)
print("=" * 70)
print("1. MITM FULL PROTOCOL TIMELINE (all message types)")
print("=" * 70)
out = docker("grep -E 'C..S |S..C |\[\*\]|\[\+\]|\[TLS\]' /tmp/mitm_monitor.log 2>/dev/null")
for line in out.split('\n'):
    print(f"  {line}")

# 2. MITM - search for "compile" and "switch" and "acc_ctl" to see decision logic
print("\n" + "=" * 70)
print("2. ACCELERATION DECISION LOGS (compile, switch, tun2proxy)")
print("=" * 70)
out = docker("grep -i 'compile\|acc_switch\|tun2proxy\|open.*tun\|create.*tun\|tun163\|acc_ctl\|BoundUser\|!l' /tmp/mitm_monitor.log 2>/dev/null")
for line in out.split('\n'):
    print(f"  {line}")

# 3. Check all device configs received (what the server is sending)
print("\n" + "=" * 70)
print("3. DEVICE CONFIGS received (extract keys)")
print("=" * 70)
out = docker("grep -oP 'Device \(0x06\).*?fields=\{[^}]*\}' /tmp/mitm_monitor.log 2>/dev/null | head -10")
for line in out.split('\n'):
    print(f"  {line[:300]}")
    print()

# 4. uuplugin FDs - specifically look for TUN or /dev/net/tun
print("=" * 70)
print("4. UUPLUGIN FDs - any TUN?")
print("=" * 70)
out = docker("ls -la /proc/115/fd/ 2>/dev/null | grep -i 'tun\|/dev'")
print(f"  TUN-related FDs: {out if out else '[NONE - no TUN fd found]'}")

# 5. What IS the TUN state? Is it actually attached to anything?
print("\n" + "=" * 70)
print("5. TUN163 OWNERSHIP")
print("=" * 70)
out = docker("cat /proc/net/unix 2>/dev/null | grep -i tun || echo 'no unix socket for tun'")
print(f"  Unix sockets for TUN: {out[:300]}")
out = docker("fuser /dev/net/tun 2>/dev/null || echo 'fuser not available'")
print(f"  fuser /dev/net/tun: {out}")

# 6. Check: does uuplugin have permission to open TUN?
print("\n" + "=" * 70)
print("6. /dev/net/tun accessibility")
print("=" * 70)
out = docker("ls -la /dev/net/tun 2>/dev/null")
print(f"  {out}")

# 7. Full MITM log from BoundUser onwards (complete unfiltered)
print("\n" + "=" * 70)
print("7. MITM - from BoundUser to present (unfiltered)")
print("=" * 70)
out = docker("grep -A 500 'BoundUser' /tmp/mitm_monitor.log 2>/dev/null | head -60")
for line in out.split('\n')[:60]:
    print(f"  {line}")

# 8. Check Guardian pipe - is uuplugin communicating with guardian?
print("\n" + "=" * 70)
print("8. GUARDIAN PIPE STATUS")  
print("=" * 70)
out = docker("ls -la /proc/115/fd/ 2>/dev/null")
# Look for pipe or socket between uuplugin and guardian
for line in out.split('\n'):
    if 'pipe' in line or 'socket' in line:
        print(f"  {line}")

# 9. Last MITM lines to see current state
print("\n" + "=" * 70)
print("9. MITM - LAST 20 LINES")
print("=" * 70)
out = docker("tail -20 /tmp/mitm_monitor.log 2>/dev/null")
for line in out.split('\n'):
    print(f"  {line}")

# 10. Check current connection state via ss/netstat  
print("\n" + "=" * 70)
print("10. CONNECTIONS TO H3C (106.2.95.34:16000)")  
print("=" * 70)
out = docker("ss -tnp 2>/dev/null | grep -E '106.2.95|16000' || netstat -tnp 2>/dev/null | grep -E '106.2.95|16000'")
print(f"  {out}")

# 11. Entry.sh wrapper verification - check what wrappers are installed
print("\n" + "=" * 70)
print("11. WRAPPER BINARIES CHECK")
print("=" * 70)
for bin in ['nft', 'iptables', 'xtables-nft-multi', 'xtables-legacy-multi']:
    out = docker(f"file /usr/sbin/{bin} 2>/dev/null; ls -la /usr/sbin/{bin} 2>/dev/null; head -1 /usr/sbin/{bin} 2>/dev/null")
    print(f"  --- {bin} ---")
    for line in out.split('\n')[:3]:
        print(f"    {line}")

ssh.close()
print("\nDone")
