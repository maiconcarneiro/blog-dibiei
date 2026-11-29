# Script......: updateScripts.sh
# Description.: Downloads the latest mcsqlkit (main branch zip from GitHub) and overwrites the
#               scripts in the current directory (the shared folder is replaced).
# Syntax......: sh updateScripts.sh
# Parameters..: none
# Example.....: sh updateScripts.sh
# Notes.......: Requires wget and unzip. Run it inside the mcsqlkit directory.
# Author......: Maicon Carneiro (dibiei.blog)

rm -f main.zip
wget "https://github.com/maiconcarneiro/mcsqlkit/archive/refs/heads/main.zip"
unzip -qo main.zip
rm -rf shared
mv mcsqlkit-main/* .
rm -rf mcsqlkit-main