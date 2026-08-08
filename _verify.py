#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Verify ld-musl approach: nft/iptables/tun163/t2p"""
import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def run(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    return out, err

def docker(cmd):
    return run(f"docker exec nx30pro-qemu {cmd}")

print("=" * 60)
print("1. NFT TABLES (no SIGSEGV expected)")
print("=" * 60)
out, err = docker("nft list tables 2>&1")
print(out[:1000])
if err:
    print(f"STDERR: {err[:300]}")

print("\n" + "=" * 60)
print("2. XU_ACC_MAIN_nat rules")
print("=" * 60)
out, err = docker("nft list table ip XU_ACC_MAIN_nat 2>&1")
print(out[:500])

print("\n" + "=" * 60)
print("3. XU_ACC_MAIN_mangle rules")
print("=" * 60)
out, err = docker("nft list table ip XU_ACC_MAIN_mangle 2>&1")
print(out[:500])

print("\n" + "=" * 60)
print("4. iptables NAT rules")
print("=" * 60)
out, err = docker("iptables -t nat -L -n 2>&1")
print(out[:1000])

print("\n" + "=" * 60)
print("5. uuplugin stderr (last 15 lines)")
print("=" * 60)
out, err = docker("tail -15 /tmp/uuplugin_stderr.log 2>&1")
print(out[:2000])

print("\n" + "=" * 60)
print("6. TUN163 traffic")
print("=" * 60)
out, err = docker("cat /proc/net/dev 2>&1 | grep -E 'tun163|tun164|utun'")
print(out[:500])

print("\n" + "=" * 60)
print("7. conntrack (accelerated IPs)")
print("=" * 60)
out, err = docker("conntrack -L 2>&1 | head -30")
print(out[:2000])

print("\n" + "=" * 60)
print("8. Check for FATAL errors")
print("=" * 60)
out, err = docker("grep -i 'fatal\\|SIGSEGV' /tmp/uuplugin_stderr.log 2>&1 | tail -10")
print(out[:1000] if out else "[OK] No FATAL or SIGSEGV errors!")

print("\n" + "=" * 60)
print("9. TUN interfaces status")
print("=" * 60)
out, err = docker("ip -s link show tun163 2>&1; echo '---'; ip -s link show tun164 2>&1")
print(out[:1000])

ssh.close()
print("\n=== Verification complete ===")
