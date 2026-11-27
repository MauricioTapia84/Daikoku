FROM nginx:1.27-alpine

COPY web/nginx.conf /etc/nginx/conf.d/default.conf
COPY web/dashboard.html /usr/share/nginx/html/dashboard.html
COPY web/dashboard.js /usr/share/nginx/html/dashboard.js
COPY docs/data/evidence /usr/share/nginx/html/docs/evidence

EXPOSE 80
