# NEXUS Setup & Deployment Guide

## 1. Prerequisites
- Windows 10/11 host with Python 3.10+ (verified on Python 3.14.6).
- Phone and laptop connected to the same private Wi-Fi network or hotspot.

## 2. Environment Setup
```powershell
cd <path-to-nexus>
copy .env.example .env
# Edit .env to customize NEXUS_ALLOWED_ROOTS, NEXUS_PORT, or NEXUS_TLS_ENABLED
```

## 3. Running NEXUS
```powershell
.\scripts\start_nexus.ps1
```
Or directly:
```powershell
.\.venv\Scripts\python.exe -m host.app.main
```

## 4. Windows Firewall Note
If the phone cannot reach `http://<laptop-ip>:8443/` over Wi-Fi:
1. Ensure your Wi-Fi network is set to **Private** (or allow inbound TCP `8443` on your local subnet in Windows Defender Firewall).
2. If using a mobile hotspot, verify client isolation is not blocking device-to-device traffic.

## 5. Optional Windows Startup Integration
To register or remove a logon Scheduled Task for NEXUS:
```powershell
.\scripts\register_startup.ps1
# To remove:
.\scripts\register_startup.ps1 -Unregister
```
