#!/usr/bin/env python
"""Final fixes: MITM port, entry.sh cleanup, and restart test."""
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

# 1. Kill the old process holding port 16000
print("=== 1. Fix port 16000 conflict ===")
out, _ = run("fuser -k 16000/tcp 2>&1; sleep 1; netstat -tlnp 2>/dev/null | grep 16000 || echo 'port 16000 free'")
print(out)

# 2. Stop container to add nft flush to entry.sh
print("\n=== 2. Stop container ===")
out, _ = run("docker stop nx30pro-qemu 2>&1")
print(out)
time.sleep(2)

# 3. Flush host nftables
print("\n=== 3. Flush host nftables ===")
out, _ = run("nft flush ruleset 2>&1; echo done")
print(out)

# 4. Restart container
print("\n=== 4. Start container ===")
out, _ = run("docker start nx30pro-qemu 2>&1")
print(out)
time.sleep(10)

# 5. Verify everything after restart
print("\n=== 5. nft list tables ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list tables 2>&1'")
print(out)

print("\n=== 6. MITM status ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'ps aux 2>&1 | grep mitm | grep -v grep; tail -3 /tmp/mitm_monitor.log 2>&1'")
print(out)

print("\n=== 7. iptables rules (nft backend) ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'iptables -w -t filter -L INPUT -n 2>&1 | head -20'")
print(out)

print("\n=== 8. nft filter INPUT chain ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list chain ip filter INPUT 2>&1'")
print(out)

print("\n=== 9. Client acceleration rules ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'ip rule show | grep -E \"163|179\" 2>&1'")
print(out)

print("\n=== 10. Container processes ===")
out, _ = run("docker exec nx30pro-qemu ps aux 2>&1 | grep -E 'qemu|natflush|mitm' | grep -v grep")
print(out)

ssh.close()
print("\n=== Final fixes complete ===")
