* Cert Updater

Cert updater is a set of scripts that can hook up to Let's Encrypt certbot's
deploy hooks to update all your components with the new certificate. It currently
supports:

- Proxmox Virtual Environment (PVE)
- TrueNAS
- Supermicro's X10 and X11 series motherboard IPMI
- Portainer
- OPNSense

** Directory Structure

Files are organized as follows:

- **bin**: scripts that do the actual work, separated by target
- **etc**: configuration used by scripts to deploy new certificates to each target.
Are named according to the script that uses them (e.g.: foo.py will look for etc/foo.conf)
- **deploy_hooks**: hook scripts used by certbot to invoke the deployment scripts under bin/
- **pre-hooks** and **post-hooks**: scripts triggered right before/after certificate deployment
happens. 

*** Using Pre/Post Hooks for Acquire Certs for Internal Domains

The pre/post hook feature allows your system to prepare for Let's Encrypt system interrogations like in 
the DNS challenge case. You can use it to to request certificates for an domain that is not normally
accessible to the internet (an internal domain). For instance, if you have a public domain example.com
and an internal one home.example.com, you can use this feature to temporarily expose just enough 
information on your example.com domain to allow Let's Encrypt to emit a certificate for your internal
domain. The post-hook is then used to clean things up.
