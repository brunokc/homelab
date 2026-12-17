# Maintenance Mode Support for Proxmox

"Maintenance Mode" is a mode where Proxmox boots without automatically starting any of its 
containers or VMs. This mode is useful if you're performing maintenance on your Proxmox
host and you want to prevent your VMs and container from starting automatically until you
are done.

"Maintenance Mode" is engaged when /etc/maintenance-mode is created. Its presence does the 
job of preventing the auto start of the VMs and containers. It does NOT prevent manual 
start of them. Once you're done, just remove the /etc/maintenance-mode file to revert 
Proxmox to its normal behavior.

## Installation

1. Copy the files in this directory to your host starting from the root (/):

```bash
cp -aruv . /
```

You're done!

## TODO

1. Add support for "Maintenance Mode" in the UI:
  1. Show when "Maintenance Mode" is in effect
  2. Add the ability to enter and leave "Maintenance Mode" from the UI somehow.
