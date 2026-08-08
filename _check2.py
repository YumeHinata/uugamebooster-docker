#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Check uuplugin after 30s settle time"""
import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='root', password='HADESsamlechen12', timeout=30)

def docker(cmd):
    stdin, stdout, stderr = ssh.exec_command(f"docker exec nx30pro-qemu sh -c '{cmd}'", timeout=15)
    return stdout.read().decode().strip()

time.sleep(30)

print("=== STDERR (last 20 lines) ===")
print(docker("tail -20 /tmp/uuplugin_stderr.log"))

print("\n=== NFT XU_ACC_MAIN_nat ===")
print(docker("nft list table ip XU_ACC_MAIN_nat 2>&1 | head -30"))

print("\n=== XU_ACC_DEVICE tables ===")
print(docker("nft list tables 2>&1 | grep XU_ACC_DEVICE || echo '(none yet)'"))

print("\n=== TUN163 traffic ===")
print(docker("cat /proc/net/dev | grep tun163"))

print("\n=== iptables NAT (XU rules) ===")
print(docker("iptables -t nat -L -n 2>&1 | head -20"))

print("\n=== FATAL count ===")
print(f"FATAL lines: {docker('grep -c fatal /tmp/uuplugin_stderr.log 2>/dev/null || echo 0')}")

print("\n=== Guardian PID ===")
print(docker("ps aux 2>&1 | grep -E 'guardian|uuplugin' | grep -v grep"))

print("\n=== Container uptime ===")
print(docker("cat /proc/1/status 2>&1 | grep -i '^Name'"))

ssh.close()
print("\nDone")
