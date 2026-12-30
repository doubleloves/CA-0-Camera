#!/bin/sh
#
# launcher.sh - startup script for app on FreeBSD/Linux
#
# This goes in /etc/rc.d and gets run at run-time.

case "$2" in
 
    start)
    if [ -x /usr/bin/$1 ] ; then
        /usr/local/sbin/kill.sh $1
        rm -f /var/run/$1.pid
        echo -n " $1"
        /usr/bin/$1 wlan0 &
    fi
    ;;

    stop)
    /usr/local/sbin/kill.sh $1
    rm -f /var/run/$1.pid
    ;;
            
    *)
    echo "usage: $0 AppName { start | stop }" >&2
    exit 1
    ;;
                             
esac

