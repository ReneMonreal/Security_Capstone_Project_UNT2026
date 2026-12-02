# Gateway = the ONLY container on both networks.
# Config is baked in (no bind mount), so Docker never needs access to your Mac's files.
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
