#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test ld-musl approach on live container"""
import sys, io, paramiko
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def run(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode().strip(), stderr.read().decode().strip()

# Must have /host mounted first - let's check
print("=== Check /host availability ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'ls /host/lib/ld-musl-x86_64.so.1 2>/dev/null && echo EXISTS || echo MISSING'")
print(f"/host/lib/ld-musl-x86_64.so.1: {out}")

if 'MISSING' in out:
    print("ERROR: /host not mounted. Cannot test ld-musl approach.")
    print("Need: docker run -v /:/host:ro ...")
    ssh.close()
    exit(1)

# Test 1: ld-musl directly running host nft
print("\n=== Test 1: ld-musl --library-path nft list tables ===")
cmd = 'docker exec nx30pro-qemu sh -c "/lib/ld-musl-x86_64.so.1 --library-path /host/lib:/host/usr/lib /host/usr/sbin/nft list tables 2>&1"'
out, err = run(cmd)
print(f"stdout: {out[:300]}")
if err:
    print(f"stderr: {err[:300]}")

# Test 2: ld-musl xtables-nft-multi  
print("\n=== Test 2: ld-musl xtables-nft-multi iptables -L ===")
cmd = 'docker exec nx30pro-qemu sh -c "/lib/ld-musl-x86_64.so.1 --library-path /host/lib:/host/usr/lib /host/usr/sbin/xtables-nft-multi iptables -L INPUT -n 2>&1 | head -10"'
out, err = run(cmd)
print(f"stdout: {out[:300]}")
if err:
    print(f"stderr: {err[:300]}")

# Test 3: Full nft operations
print("\n=== Test 3: nft add+list+delete ===")
cmd = 'docker exec nx30pro-qemu sh -c "/lib/ld-musl-x86_64.so.1 --library-path /host/lib:/host/usr/lib /host/usr/sbin/nft add table ip PROBE2 2>&1; /lib/ld-musl-x86_64.so.1 --library-path /host/lib:/host/usr/lib /host/usr/sbin/nft list table ip PROBE2 2>&1; /lib/ld-musl-x86_64.so.1 --library-path /host/lib:/host/usr/lib /host/usr/sbin/nft delete table ip PROBE2 2>&1"'
out, err = run(cmd)
print(f"stdout: {out[:300]}")
if err:
    print(f"stderr: {err[:300]}")

# Test 4: nft with debug to see what's happening
print("\n=== Test 4: nft --debug=netlink list tables (first 10 lines) ===")
cmd = 'docker exec nx30pro-qemu sh -c "/lib/ld-musl-x86_64.so.1 --library-path /host/lib:/host/usr/lib /host/usr/sbin/nft --debug=netlink list tables 2>&1 | head -15"'
out, err = run(cmd)
print(f"stdout: {out[:500]}")
if err:
    print(f"stderr: {err[:500]}")

ssh.close()
print("\n=== Done ===")
