#!/usr/bin/env python
"""Fix host-level issues and re-verify container state."""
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

# 1. Fix br_netfilter on HOST
print("=== Fixing br_netfilter on host ===")
out, err = run("echo 1 > /proc/sys/net/bridge/bridge-nf-call-iptables 2>&1; echo 'iptables='$(cat /proc/sys/net/bridge/bridge-nf-call-iptables)")
print(f"iptables: {out}")

out, err = run("echo 1 > /proc/sys/net/bridge/bridge-nf-call-ip6tables 2>&1; echo 'ip6tables='$(cat /proc/sys/net/bridge/bridge-nf-call-ip6tables)")
print(f"ip6tables: {out}")

# Also try modprobe br_netfilter
out, err = run("modprobe br_netfilter 2>&1; lsmod | grep br_netfilter")
print(f"modprobe: {out}")

# 2. Fix MITM port conflict
print("\n=== Checking port 16000 ===")
out, err = run("netstat -tlnp 2>/dev/null | grep 16000 || ss -tlnp | grep 16000")
print(out)

# 3. Restart container to apply br_netfilter from host
print("\n=== Restarting container ===")
out, err = run("docker restart nx30pro-qemu 2>&1")
print(out)

import time
time.sleep(5)

# 4. Verify br_netfilter now works inside container
print("\n=== Verifying br_netfilter in container ===")
out, err = run("docker exec nx30pro-qemu cat /proc/sys/net/bridge/bridge-nf-call-iptables 2>&1")
print(f"bridge-nf-call-iptables = {out}")
out, err = run("docker exec nx30pro-qemu cat /proc/sys/net/bridge/bridge-nf-call-ip6tables 2>&1")
print(f"bridge-nf-call-ip6tables = {out}")

# 5. Check new container logs
print("\n=== Container Logs (last 20) ===")
out, err = run("docker logs nx30pro-qemu 2>&1 | tail -20")
print(out)

# 6. Check uuplugin and guardian processes
print("\n=== Processes ===")
out, err = run("docker exec nx30pro-qemu ps aux 2>&1 | grep -E 'uuplugin|qemu|guardian|natflush|mitm'")
print(out)

# 7. Check tun163 status
print("\n=== TUN163 ===")
out, err = run("docker exec nx30pro-qemu ip link show tun163 2>&1")
print(out)

# 8. Check nft tables (verify no SIGSEGV)
print("\n=== nftables ===")
out, err = run("docker exec nx30pro-qemu sh -c 'nft list tables 2>&1'")
print(out)

# 9. Check policy routing created by uuplugin
print("\n=== Policy Routing ===")
out, err = run("docker exec nx30pro-qemu sh -c 'ip rule show | grep -E \"163|179\" 2>&1'")
print(out)

# 10. Check iptables -L -n via the wrapper (should now work with nft backend)
print("\n=== iptables filter (via wrapper) ===")
out, err = run("docker exec nx30pro-qemu sh -c 'iptables -w -t filter -L -n 2>&1 | head -30'")
print(out)

# 11. Check MITM status
print("\n=== MITM status ===")
out, err = run("docker exec nx30pro-qemu sh -c 'tail -5 /tmp/mitm_monitor.log 2>&1'")
print(out)

ssh.close()
print("\n=== Fix Complete ===")
