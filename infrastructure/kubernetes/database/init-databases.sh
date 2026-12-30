
#!/bin/bash
set -euo pipefail

echo "Creating E-Commerce databases and users..."

psql -v ON_ERROR_STOP=1 \
     -v product_password="$POSTGRES_PRODUCT_PASSWORD" \
     -v user_password="$POSTGRES_USER_PASSWORD" \
     -v order_password="$POSTGRES_ORDER_PASSWORD" \
     -v inventory_password="$POSTGRES_INVENTORY_PASSWORD" \
     --username "$POSTGRES_USER" \
     --dbname "$POSTGRES_DB" <<'SQL'

CREATE USER ecommerce_user WITH PASSWORD :'product_password';
CREATE DATABASE product_db OWNER ecommerce_user;

CREATE USER user_service_user WITH PASSWORD :'user_password';
CREATE DATABASE user_db OWNER user_service_user;

CREATE USER order_service_user WITH PASSWORD :'order_password';
CREATE DATABASE order_db OWNER order_service_user;

CREATE USER inventory_service_user WITH PASSWORD :'inventory_password';
CREATE DATABASE inventory_db OWNER inventory_service_user;

SQL

echo "All four databases created successfully."
