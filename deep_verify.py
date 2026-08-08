#!/usr/bin/env python
"""Deep verification of acceleration rules."""
import paramiko

host = '192.168.0.1'
user = 'root'
pwd = 'HADESsamlechen12'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, username=user, password=pwd, timeout=30)

def run(cmd, timeout=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    return stdout.read().decode().strip(), stderr.read().decode().strip()

# 1. Flush stale legacy tables to fix nft SIGSEGV and "legacy tables present" warning
print("=== 1. Flushing stale legacy tables ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'iptables-legacy -t filter -F 2>&1; iptables-legacy -t nat -F 2>&1; iptables-legacy -t mangle -F 2>&1; echo done'")
print(out)

# 2. Check nft list tables again (should not SIGSEGV after flush)
print("\n=== 2. nftables Tables ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list tables 2>&1'")
print(out)

# 3. Check MANGLE table (MARK rules)
print("\n=== 3. iptables MANGLE ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'iptables -w -t mangle -L -n 2>&1'")
print(out)

# 4. Check NAT table (DNAT rules for virtual IPs)
print("\n=== 4. iptables NAT ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'iptables -w -t nat -L -n 2>&1'")
print(out)

# 5. Check nft XU_ACC tables content
print("\n=== 5. nft XU_ACC_MAIN_mangle ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list table ip XU_ACC_MAIN_mangle 2>&1'")
print(out)

print("\n=== 6. nft XU_ACC_MAIN_nat ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list table ip XU_ACC_MAIN_nat 2>&1'")
print(out)

print("\n=== 7. nft XU_ACC_MAIN_filter ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list table ip XU_ACC_MAIN_filter 2>&1'")
print(out)

# 8. Check XU_ACC_DEVICE tables (per-device acceleration)
print("\n=== 8. All nft tables (filtered) ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list ruleset 2>&1 | grep -A5 \"table ip XU_ACC\" | head -60'")
print(out)

# 9. Check MITM / port 16000
print("\n=== 9. Port 16000 conflict ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'netstat -tlnp 2>/dev/null | grep 16000 || ss -tlnp | grep 16000 || echo \"port 16000 not listening in container\"'")
print(out)

# 10. Check full nft ruleset (first 100 lines)
print("\n=== 10. nft ruleset (first 80 lines) ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'nft list ruleset 2>&1 | head -80'")
print(out)

# 11. Check conntrack events
print("\n=== 11. conntrack wrapper log ===")
out, _ = run("docker exec nx30pro-qemu sh -c 'tail -10 /tmp/conntrack_wrapper.log 2>&1'")
print(out)

ssh.close()
print("\n=== Deep Verification Complete ===")
