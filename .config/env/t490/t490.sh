export GDK_SCALE=1
export GDK_DPI_SCALE=1
export QT_FONT_DPI=96
export RUSTICL_ENABLE=iris

# SSH keys in TPM
export SSH_AUTH_SOCK="$(ssh-tpm-agent --print-socket)"

export S32DS_DIR="/opt/s32-design-studio"

source "$ENV_HOME/wayland"

