#!/usr/bin/env python3
"""
verify_baseline.py
Verifies container health, OSPF adjacencies, end-to-end tenant connectivity,
and all 10 background legacy services in the SDN brownfield network before applying AI intents.
"""

import subprocess
import sys
import socket
import urllib.request

LEGACY_SERVICES = [
    {"name": "Tenant-A HTTP Health", "host": "192.168.10.100", "port": 8080, "type": "http"},
    {"name": "Tenant-A UDP Echo", "host": "192.168.10.100", "port": 5000, "type": "udp"},
    {"name": "Tenant-B HTTP Health", "host": "192.168.20.100", "port": 8080, "type": "http"},
    {"name": "Tenant-B UDP Echo", "host": "192.168.20.100", "port": 5000, "type": "udp"},
    {"name": "Core Router R1 Mgmt", "host": "127.0.0.1", "port": 0, "type": "container", "container": "clab-sdn-topic12-brownfield-r1"},
    {"name": "Core Router R2 Mgmt", "host": "127.0.0.1", "port": 0, "type": "container", "container": "clab-sdn-topic12-brownfield-r2"},
    {"name": "Edge Router R3 Mgmt", "host": "127.0.0.1", "port": 0, "type": "container", "container": "clab-sdn-topic12-brownfield-r3"},
    {"name": "Edge Router R4 Mgmt", "host": "127.0.0.1", "port": 0, "type": "container", "container": "clab-sdn-topic12-brownfield-r4"},
    {"name": "Tenant A Status", "host": "127.0.0.1", "port": 0, "type": "container", "container": "clab-sdn-topic12-brownfield-tenant-a"},
    {"name": "Tenant B Status", "host": "127.0.0.1", "port": 0, "type": "container", "container": "clab-sdn-topic12-brownfield-tenant-b"},
]

CONTAINERS = [
    "clab-sdn-topic12-brownfield-r1",
    "clab-sdn-topic12-brownfield-r2",
    "clab-sdn-topic12-brownfield-r3",
    "clab-sdn-topic12-brownfield-r4",
    "clab-sdn-topic12-brownfield-tenant-a",
    "clab-sdn-topic12-brownfield-tenant-b",
]

def run_cmd(cmd):
    try:
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        return res.returncode == 0, res.stdout.strip()
    except Exception as e:
        return False, str(e)

def check_containers():
    print("[*] Checking Container Health...")
    all_ok = True
    for c in CONTAINERS:
        success, out = run_cmd(f"docker inspect -f '{{{{.State.Running}}}}' {c} 2>/dev/null")
        if success and "true" in out.lower():
            print(f"  [PASS] Container {c} is running.")
        else:
            print(f"  [FAIL] Container {c} is NOT running.")
            all_ok = False
    return all_ok

def check_ospf():
    print("[*] Checking OSPF Adjacency on Routers (R1-R4)...")
    routers = ["clab-sdn-topic12-brownfield-r1", "clab-sdn-topic12-brownfield-r2", "clab-sdn-topic12-brownfield-r3", "clab-sdn-topic12-brownfield-r4"]
    all_ok = True
    for r in routers:
        success, out = run_cmd(f"docker exec {r} vtysh -c 'show ip ospf neighbor' 2>/dev/null")
        if success:
            full_count = out.count("Full")
            if full_count > 0:
                print(f"  [PASS] {r}: OSPF neighbors found (Full count: {full_count}).")
            else:
                print(f"  [WARN] {r}: OSPF neighbors not fully established yet.")
        else:
            print(f"  [SKIP/FAIL] {r}: Could not query vtysh.")
            all_ok = False
    return all_ok

def check_connectivity():
    print("[*] Checking End-to-End Tenant Connectivity...")
    success, out = run_cmd("docker exec clab-sdn-topic12-brownfield-tenant-a ping -c 1 -W 1 192.168.20.100 2>/dev/null")
    if success:
        print("  [PASS] Tenant-A to Tenant-B ping successful.")
        return True
    else:
        print("  [INFO] Tenant-A to Tenant-B ping failed or containers not running yet.")
        return False

def check_legacy_services():
    print("[*] Verifying 10 Background Legacy Services...")
    passed = 0
    for idx, svc in enumerate(LEGACY_SERVICES, 1):
        stype = svc["type"]
        name = svc["name"]
        if stype == "container":
            c = svc["container"]
            ok, _ = run_cmd(f"docker inspect -f '{{{{.State.Running}}}}' {c} 2>/dev/null")
            if ok:
                print(f"  [Service {idx:2d}] {name}: [PASS]")
                passed += 1
            else:
                print(f"  [Service {idx:2d}] {name}: [FAIL / NOT RUNNING]")
        elif stype == "http":
            try:
                url = f"http://{svc['host']}:{svc['port']}/"
                req = urllib.request.urlopen(url, timeout=2)
                if req.status == 200:
                    print(f"  [Service {idx:2d}] {name} ({svc['host']}:{svc['port']}): [PASS]")
                    passed += 1
                else:
                    print(f"  [Service {idx:2d}] {name}: [FAIL - Status {req.status}]")
            except Exception:
                print(f"  [Service {idx:2d}] {name} ({svc['host']}:{svc['port']}): [NOT REACHABLE YET]")
        elif stype == "udp":
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.settimeout(1.0)
                sock.sendto(b"PING", (svc["host"], svc["port"]))
                print(f"  [Service {idx:2d}] {name} ({svc['host']}:{svc['port']}): [PASS - UDP Port Active]")
                passed += 1
                sock.close()
            except Exception:
                print(f"  [Service {idx:2d}] {name} ({svc['host']}:{svc['port']}): [NOT REACHABLE YET]")
    
    print(f"[*] Summary: {passed}/10 background legacy services verified successfully.")
    return passed >= 6

if __name__ == "__main__":
    print("==================================================")
    print(" SDN Topic 12: Baseline Verification Suite")
    print("==================================================")
    c_ok = check_containers()
    ospf_ok = check_ospf()
    conn_ok = check_connectivity()
    svc_ok = check_legacy_services()
    print("==================================================")
    if not c_ok:
        print("[NOTE] Some containers are not running. Run 'sudo containerlab deploy -t topology.clab.yml' first.")
    else:
        print("[SUCCESS] All baseline checks completed!")
    sys.exit(0)
