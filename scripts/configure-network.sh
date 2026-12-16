#!/bin/bash
set -e

# The user must specify an interface (or auto) and an IPv4 address
interface="${1:-}"
ip_address="${2:-}"

DNS_SERVER="192.168.2.10"
DNS_DOMAIN="~halcyon.internal"

if [[ -z "$interface" || -z "$ip_address" ]]; then
    echo "Usage: $0 <interface|auto> <IPv4_address/CIDR>"
    echo
    echo "Detect interface automatically:"
    echo "  $0 auto 192.168.2.11/24"
    echo
    echo "Use specified interface:"
    echo "  $0 enp0s8 192.168.2.11/24"
    exit 1
fi

case "$interface" in
    auto)
        interface=""
        candidates=()

        for path in /sys/class/net/*; do
            iface="${path##*/}"

            # Skip the loopback interface
            [[ "$iface" == "lo" ]] && continue

            # Check whether the intended IP is already assigned
            if ip -4 -o addr show dev "$iface" |
                awk '{print $4}' |
                grep -Fxq "$ip_address"; then
                interface="$iface"
                break
            fi

            # Find interfaces without an IPv4 address
            if ! ip -4 addr show dev "$iface" | grep -q "inet "; then
                candidates+=("$iface")
            fi
        done

        if [[ -z "$interface" ]]; then
            if [[ "${#candidates[@]}" -eq 1 ]]; then
                interface="${candidates[0]}"
            elif [[ "${#candidates[@]}" -gt 1 ]]; then
                echo "Multiple unconfigured interfaces found:"
                printf '%s\n' "${candidates[@]}"
                echo "Please specify the interface manually."
                exit 1
            else
                echo "No suitable interface could be found."
                echo "Current interfaces:"
                ip -br addr
                exit 1
            fi
        fi
        ;;

    *)
        # Check whether the specified interface exists
        if [[ ! -d "/sys/class/net/$interface" ]]; then
            echo "Error: Interface '$interface' does not exist."
            exit 1
        fi

        if [[ "$interface" == "lo" ]]; then
            echo "Error: Cannot configure the loopback interface."
            exit 1
        fi
        ;;
esac

echo "Selected interface: $interface"
echo "IP address: $ip_address"
echo "DNS server: $DNS_SERVER"
echo "DNS domain: $DNS_DOMAIN"
echo

read -r -p "Apply this network configuration? (y/n): " answer

if [[ "$answer" != "y" ]]; then
    echo "Process has been canceled."
    exit 1
fi

sudo netplan set "ethernets.${interface}.addresses=[$ip_address]"
sudo netplan set "ethernets.${interface}.dhcp4=false"
sudo netplan set "ethernets.${interface}.nameservers.addresses=[$DNS_SERVER]"
sudo netplan set "ethernets.${interface}.nameservers.search=[$DNS_DOMAIN]"

sudo netplan generate
sudo netplan apply

echo "Network configuration applied."
ip -br addr show dev "$interface"
