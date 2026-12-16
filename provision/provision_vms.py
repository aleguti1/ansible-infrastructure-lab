import subprocess
from pathlib import Path

UBUNTU_ISO_NAME = "ubuntu-26.04.1-live-server-amd64.iso"
UBUNTU_ISO = str(Path(__file__).resolve().parent / UBUNTU_ISO_NAME)
INTERNAL_NETWORK = "ANSIBLENET"
GROUP = "/HALCYON"

virtual_machines = [
    {
        "vm_name": "linux01",
        "iso_path": UBUNTU_ISO,
        "os_type": "Ubuntu_64",
        "ram": 2,  # Gigabytes of RAM
        "cores": 1,
        "disk_space": 25,  # Gigabytes of storage space
        "username": "localadmin",
        "password": "YOUR_PASSWORD_HERE",
        "ssh_port": 2223  # Port on one's local machine used to SSH to the VM
    }
]

def vm_exists(vm_name: str) -> bool:
    """
    Checks whether a virtual machine is already registered in VirtualBox

    Args:
        vm_name: The name of the virtual machine to check

    Returns:
        True if the VM exists, false otherwise
    """
    result = subprocess.run(
        ["VBoxManage", "showvminfo", vm_name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    return result.returncode == 0

for vm in virtual_machines:
    if vm_exists(vm["vm_name"]):
        print(f"VM '{vm['vm_name']}' already exists. Skipping...")
        continue

    # Create the virtual machine
    createvm_command = [
        "VBoxManage", "createvm", 
        "--name", vm['vm_name'],
        "--ostype", vm['os_type'],
        "--groups", GROUP,
        "--register"
    ] 
    subprocess.run(createvm_command, check=True)
    
    # Add network adapters and RAM and CPU allocation
    modifyvm_command = [
        "VBoxManage", "modifyvm", vm['vm_name'],
        "--memory", str(vm['ram'] * 1024),
        "--cpus", str(vm['cores']),
        "--nic1", "nat",  # Network adapter 1 using NAT
        "--nic2", "intnet",  # Network adapter 2 using Internal Network
        "--intnet2", INTERNAL_NETWORK,
        "--nat-pf1", f"ssh,tcp,127.0.0.1,{vm['ssh_port']},,22"
    ]  
    subprocess.run(modifyvm_command, check=True)

    # Identify the path where the VM was created
    show_command = [
            "VBoxManage", "showvminfo", vm['vm_name'], "--machinereadable"
        ]
    
    show_result  = subprocess.run(show_command, capture_output=True, text=True, check=True)

    vm_path = dict(
        line.split("=", 1)  # Ensure it only splits at the first =
        for line in show_result.stdout.splitlines()
        if "=" in line
    )["CfgFile"]

    vm_path = vm_path.strip('"')  # Remove the quotes
    vm_folder = Path(vm_path).parent  # The parent folder for the VM as a whole
    disk_path = vm_folder / f"{vm['vm_name']}.vdi"

    # Creates a virtual disk (.vdi file) for the VM
    createmedium_command = [
        "VBoxManage", "createmedium", "disk",
        "--filename", str(disk_path),
        "--size", str(vm['disk_space'] * 1000),
        "--variant", "Standard"  # Dynamically allocates storage
    ]
    subprocess.run(createmedium_command, check=True)

    # Adds a storage controller to the VM
    storagectl_command = [
        "VBoxManage", "storagectl", vm['vm_name'],
        "--name", "SATA",
        "--add", "sata",  # Specify type of system bus
    ]
    subprocess.run(storagectl_command, check=True)

    # Attaches the virtual hard drive to the VM's SATA controller
    storageattach_command = [
        "VBoxManage", "storageattach", vm['vm_name'],
        "--storagectl", "SATA",  # Name of storage controller created by the previous command
        "--port", "0",
        "--device", "0",
        "--type", "hdd",
        "--medium", str(disk_path)  # Specifies the .vdi file
    ]
    subprocess.run(storageattach_command, check=True)

    # Manages unattended installation
    unattended_command = [
        "VBoxManage", "unattended", "install", vm['vm_name'],
        "--iso", vm['iso_path'],
        "--user", vm['username'],
        "--user-password", vm['password'],
        "--post-install-command",  # Ensure SSH server is installed
        "apt-get update && apt-get install -y openssh-server"
    ]
    subprocess.run(unattended_command, check=True)

    # Start the VM
    start_command = [
        "VBoxManage", "startvm", vm['vm_name'],
        "--type", "gui"
    ]
    subprocess.run(start_command, check=True)

