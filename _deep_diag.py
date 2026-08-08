#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Deep diagnosis: capture ALL data, no filtering, no guessing.
Objective: understand why connection closes after Device config,
why XU_ACC tables remain empty.
"""
import paramiko, sys

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def docker(cmd, timeout=20):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=timeout)
    out = stdout.read().decode(errors='replace').strip()
    err = stderr.read().decode(errors='replace').strip()
    return out, err

def hostrun(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors='replace').strip()
    err = stderr.read().decode(errors='replace').strip()
    return out, err

# ============================================================
# 1. MITM FULL LOG - no grep, raw content
# ============================================================
print("=" * 70)
print("1. MITM FULL LOG (raw dump, last 200 lines)")
print("=" * 70)
out, _ = docker("tail -200 /tmp/mitm_monitor.log 2>/dev/null")
if out:
    for line in out.split('\n'):
        print(line)
else:
    print("  [MITM log empty or not found]")

# ============================================================
# 2. MITM log - line count and first/last timestamps
# ============================================================
print("\n" + "=" * 70)
print("2. MITM LOG SIZE + TIME RANGE")
print("=" * 70)
out, _ = docker("wc -l /tmp/mitm_monitor.log 2>/dev/null")
print(f"  Total lines: {out}")
out, _ = docker("head -3 /tmp/mitm_monitor.log 2>/dev/null")
print(f"  First 3 lines: {out}")
out, _ = docker("tail -3 /tmp/mitm_monitor.log 2>/dev/null")
print(f"  Last 3 lines: {out}")

# ============================================================
# 3. uuplugin stderr - COMPLETE
# ============================================================
print("\n" + "=" * 70)
print("3. UUPLUGIN STDERR (complete)")
print("=" * 70)
out, _ = docker("cat /tmp/uuplugin_stderr.log 2>/dev/null")
if out:
    for line in out.split('\n'):
        print(f"  {line}")
else:
    print("  [empty]")

# ============================================================
# 4. uuplugin stdout (entry.sh heartbeats via docker logs)
# ============================================================
print("\n" + "=" * 70)
print("4. DOCKER LOGS (entry.sh output, last 80 lines)")
print("=" * 70)
stdin, stdout, stderr = ssh.exec_command("docker logs nx30pro-qemu --tail 80 2>&1", timeout=10)
out = stdout.read().decode(errors='replace').strip()
for line in out.split('\n'):
    print(f"  {line}")

# ============================================================
# 5. nft - show ALL tables with content
# ============================================================
print("\n" + "=" * 70)
print("5. NFT ALL TABLES (with rules content)")
print("=" * 70)
tables_out, _ = docker("nft list tables 2>&1")
for table_line in tables_out.split('\n'):
    table_line = table_line.strip()
    if not table_line or not table_line.startswith('table '):
        continue
    # Extract family and table name
    parts = table_line.split()
    if len(parts) >= 3:
        family = parts[1]
        tname = parts[2]
        rules, _ = docker(f"nft list table {family} {tname} 2>&1")
        # Only print if table has rules (not just empty braces)
        if rules and '{' in rules and '}' in rules:
            body = rules[rules.index('{'):rules.rindex('}')+1]
            if len(body) > 5:  # more than just "{\n}"
                print(f"  --- {family} {tname} ---")
                for r in rules.split('\n'):
                    print(f"    {r}")
            else:
                print(f"  [empty] {family} {tname}")
        else:
            print(f"  [empty] {family} {tname}")

# ============================================================
# 6. iptables COMPLETE dump - all tables
# ============================================================
print("\n" + "=" * 70)
print("6. IPTABLES FULL DUMP (nat + filter + mangle)")
print("=" * 70)
for tbl in ['nat', 'filter', 'mangle']:
    out, _ = docker(f"iptables -t {tbl} -L -n -v 2>&1")
    print(f"  --- TABLE: {tbl} ---")
    for line in out.split('\n'):
        print(f"    {line}")
    print()

# ============================================================
# 7. ip link/addr - all interfaces  
# ============================================================
print("=" * 70)
print("7. ALL NETWORK INTERFACES")
print("=" * 70)
out, _ = docker("ip -s -d link show 2>&1 | head -120")
print(out[:3000])

# ============================================================
# 8. ip rule - policy routing
# ============================================================
print("\n" + "=" * 70)
print("8. IP RULE (policy routing)")
print("=" * 70)
out, _ = docker("ip rule list 2>&1")
print(out[:2000])

# ============================================================
# 9. Process tree + /proc info
# ============================================================
print("\n" + "=" * 70)
print("9. PROCESS TREE")
print("=" * 70)
out, _ = docker("ps auxf 2>&1")
for line in out.split('\n')[:30]:
    print(f"  {line}")

# ============================================================
# 10. Guardian connection - is it alive?
# ============================================================
print("\n" + "=" * 70)
print("10. GUARDIAN STATUS")
print("=" * 70)
out, _ = docker("ls -la /proc/123/fd/ 2>/dev/null || echo 'guardian PID 123 not found'")
print(f"  Guardian FDs: {out[:500]}")
out, _ = docker("cat /proc/123/status 2>/dev/null | head -10 || echo 'no proc'")
print(f"  Guardian status: {out[:500]}")

# ============================================================
# 11. uuplugin - check its open FDs (especially sockets and TUN)
# ============================================================
print("\n" + "=" * 70)
print("11. UUPLUGIN (PID 115) - open file descriptors")
print("=" * 70)
out, _ = docker("ls -la /proc/115/fd/ 2>/dev/null")
print(f"  uuplugin FDs: {out[:2000]}")
out, _ = docker("cat /proc/115/net/udp /proc/115/net/udp6 2>/dev/null | head -20")
print(f"  uuplugin UDP sockets: {out[:500]}")

# ============================================================
# 12. tun2proxy - does it exist? is it running?
# ============================================================
print("\n" + "=" * 70)
print("12. tun2proxy check")
print("=" * 70)
out, _ = docker("ls -la /proc/*/exe 2>/dev/null | xargs readlink 2>/dev/null | grep -i 'proxy\\|tun2'")
print(f"  tun2proxy binaries: {out[:500]}")
out, _ = docker("find /proc -name 'comm' -exec grep -l 'tun2\\|proxy' {} \\; 2>/dev/null | head -5")
print(f"  tun2proxy processes: {out[:300]}")

# ============================================================
# 13. strace check - what syscalls is uuplugin making NOW?
# ============================================================
print("\n" + "=" * 70)
print("13. STRACE snapshot (5 seconds of uuplugin syscalls)")
print("=" * 70)
out, _ = docker("timeout 5 strace -f -p 115 -e trace=network,sendto,recvfrom,write,read,close,connect 2>&1 | tail -40", timeout=10)
for line in out.split('\n'):
    # Filter noise
    if 'resumed' in line or '= ?' in line:
        continue
    print(f"  {line}")

# ============================================================
# 14. MITM - extract all unique message types to see protocol flow
# ============================================================
print("\n" + "=" * 70)
print("14. MITM PROTOCOL FLOW (message types timeline)")
print("=" * 70)
out, _ = docker("grep -oP 'C..S \\w+|S..C \\w+|\\[\\*\\]|\\[\\+\\]|\\[TLS\\]' /tmp/mitm_monitor.log 2>/dev/null | head -60")
for line in out.split('\n')[:60]:
    print(f"  {line}")

# ============================================================
# 15. Check for tcp_mtu_probing and other sysctl
# ============================================================
print("\n" + "=" * 70)
print("15. SYSCTL (relevant network params)")
print("=" * 70)
for key in ['net.ipv4.tcp_mtu_probing', 'net.ipv4.ip_forward', 'net.bridge.bridge-nf-call-iptables']:
    out, _ = docker(f"cat /proc/sys/{key.replace('.', '/')} 2>/dev/null")
    print(f"  {key} = {out}")

# ============================================================
# 16. Raw conntrack - MARK connections  
# ============================================================
print("\n" + "=" * 70)
print("16. CONNTRACK WITH MARKS")
print("=" * 70)
out, _ = docker("conntrack -L 2>&1 | grep -E 'mark=[1-9]' | head -20")
if out:
    for line in out.split('\n')[:20]:
        print(f"  {line}")
else:
    print("  [No marked connections found in conntrack]")

ssh.close()
print("\n" + "=" * 70)
print("DIAGNOSIS COMPLETE - review raw data above")
print("=" * 70)
