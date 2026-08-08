#!/usr/bin/env python
"""Final cleanup and restart."""
import paramiko, time

host = '192.168.0.1'
user = 'root'
pwd = 'HADESsamlechen12'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, username=user, password=pwd, timeout=30)

def run(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode().strip(), stderr.read().decode().strip()

# Kill old container
print("=== Stopping old UUgamebooster ===")
out, _ = run("docker stop UUgamebooster 2>&1; docker rm UUgamebooster 2>&1")
print(out)

# Flush and restart
print("\n=== Flush nft + restart nx30pro-qemu ===")
out, _ = run("nft flush ruleset 2>&1; docker restart nx30pro-qemu 2>&1")
print(out)
time.sleep(12)

# Final status
print("\n=== MITM ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'tail -5 /tmp/mitm_monitor.log 2>&1'")
print(out)

print("\n=== Processes ===")
out, _ = run("docker exec nx30pro-qemu ps aux 2>&1 | grep -E 'qemu|natflush|mitm' | grep -v grep")
print(out)

print("\n=== nft tables ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list tables 2>&1'")
print(out)

print("\n=== nft ruleset ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list ruleset 2>&1'")
print(out)

print("\n=== ip rule acceleration ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'ip rule show | grep -E \"163|179\" 2>&1'")
print(out)

ssh.close()
print("\n=== Complete ===")
