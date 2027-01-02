#!/bin/bash
# Packs automatio-1.0.2.mkp with Checkmk's own tool in a throwaway site.
set -euo pipefail
image=${1:?image}
site=/omd/sites/cmk
docker run -d --name packer -e CMK_PASSWORD=test-pass-1 "$image" >/dev/null
until docker exec packer su - cmk -c "omd status" >/dev/null 2>&1; do sleep 3; done
docker cp notifications/automatio packer:$site/local/share/check_mk/notifications/automatio
docker exec packer mkdir -p $site/local/lib/python3/cmk_addons/plugins/automatio/rulesets
docker cp automatio/rulesets/notification.py packer:$site/local/lib/python3/cmk_addons/plugins/automatio/rulesets/notification.py
# One licence file with a plain name. Checkmk Exchange refused 1.0.1, where the texts lay in the doc part as LICENSE-GPL-2.0 and LICENSE-MIT.
{
  echo "You may use this package under the terms of the MIT License or of the GNU General Public License, version 2, whichever you choose. Both texts follow."
  printf '\n----------------------------------------\n\n'; cat LICENSE-MIT
  printf '\n----------------------------------------\n\n'; cat LICENSE-GPL-2.0
} > LICENSE
docker cp LICENSE packer:$site/local/lib/python3/cmk_addons/plugins/automatio/LICENSE
rm LICENSE
docker cp manifest packer:$site/automatio.manifest
docker exec packer chown -R cmk:cmk $site/local $site/automatio.manifest
docker exec packer su - cmk -c "mkp package automatio.manifest"
docker cp packer:$site/var/check_mk/packages_local/automatio-1.0.2.mkp .
chmod 644 automatio-1.0.2.mkp
docker stop packer >/dev/null
tar tzf automatio-1.0.2.mkp
# the same parts and kinds of names as packages that are on the Exchange
[ "$(tar tzf automatio-1.0.2.mkp | tr '\n' ' ')" = "info info.json cmk_addons_plugins.tar notifications.tar " ]
[ "$(tar xzOf automatio-1.0.2.mkp cmk_addons_plugins.tar | tar t | sort | tr '\n' ' ')" = "automatio/LICENSE automatio/rulesets/notification.py " ]
[ "$(tar xzOf automatio-1.0.2.mkp notifications.tar | tar t)" = "automatio" ]
