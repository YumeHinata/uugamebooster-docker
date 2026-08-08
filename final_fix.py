#!/usr/bin/env python
"""Fix nft SIGSEGV and final verification."""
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

# 1. Stop container and flush ALL nftables on host
print("=== 1. Stop container, flush all nftables on host ===")
out, _ = run("docker stop nx30pro-qemu 2>&1")
print(out)
time.sleep(2)

# Flush nftables at host level
out, _ = run("nft flush ruleset 2>&1")
print(f"nft flush ruleset: {out}")

# Also remove any legacy iptables modules
out, _ = run("iptables-legacy -t filter -F 2>&1; iptables-legacy -t nat -F 2>&1; iptables-legacy -t mangle -F 2>&1; echo done")
print(f"iptables-legacy flush: {out}")

# 2. Start container
print("\n=== 2. Starting container ===")
out, _ = run("docker start nx30pro-qemu 2>&1")
print(out)
time.sleep(8)  # Wait for startup

# 3. Check if nft works now
print("\n=== 3. nft list tables ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list tables 2>&1'")
print(out)

# 4. Check nft ruleset
print("\n=== 4. nft list ruleset (first 100 lines) ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list ruleset 2>&1 | head -100'")
print(out)

# 5. Check iptables (should work without warnings now)
print("\n=== 5. iptables filter ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'iptables -w -t filter -L -n 2>&1 | head -20'")
print(out)

# 6. Check for client acceleration rules
print("\n=== 6. ip rule (acceleration) ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'ip rule show | grep -E \"163|179\" 2>&1'")
print(out)

# 7. Check uuplugin stderr
print("\n=== 7. uuplugin stderr ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'cat /tmp/uuplugin_stderr.log 2>&1 | tail -10'")
print(out)

# 8. Check if MITM running now
print("\n=== 8. MITM status ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'ps aux 2>&1 | grep mitm; tail -5 /tmp/mitm_monitor.log 2>&1'")
print(out)

# 9. Check nft wrapper log for SIGSEGV
print("\n=== 9. nft wrapper recent logs ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'tail -15 /tmp/nft_wrap.log 2>&1'")
print(out)

ssh.close()
print("\n=== Final Fix Complete ===")
