#!/bin/bash
# Packs automatio-1.0.1.mkp with Checkmk's own tool in a throwaway site.
set -euo pipefail
image=${1:?image}
site=/omd/sites/cmk
docker run -d --name packer -e CMK_PASSWORD=test-pass-1 "$image" >/dev/null
until docker exec packer su - cmk -c "omd status" >/dev/null 2>&1; do sleep 3; done
docker cp notifications/automatio packer:$site/local/share/check_mk/notifications/automatio
docker exec packer mkdir -p $site/local/lib/python3/cmk_addons/plugins/automatio/rulesets
docker cp automatio/rulesets/notification.py packer:$site/local/lib/python3/cmk_addons/plugins/automatio/rulesets/notification.py
docker exec packer mkdir -p $site/local/share/doc/check_mk/automatio
docker cp LICENSE-MIT packer:$site/local/share/doc/check_mk/automatio/LICENSE-MIT
docker cp LICENSE-GPL-2.0 packer:$site/local/share/doc/check_mk/automatio/LICENSE-GPL-2.0
docker cp manifest packer:$site/automatio.manifest
docker exec packer chown -R cmk:cmk $site/local $site/automatio.manifest
docker exec packer su - cmk -c "mkp package automatio.manifest"
docker cp packer:$site/var/check_mk/packages_local/automatio-1.0.1.mkp .
chmod 644 automatio-1.0.1.mkp
docker stop packer >/dev/null
tar tzf automatio-1.0.1.mkp
