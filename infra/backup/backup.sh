#!/bin/bash

set -euo pipefail

# Configuration
BACKUP_DIR="/backups"
DATE=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS=7

# Create backup directory
mkdir -p $BACKUP_DIR

echo "Starting backup process..."

# PostgreSQL backup
echo "Backing up PostgreSQL..."
docker exec -e PGPASSWORD="$DB_PASSWORD" stock-analyzer-postgres-1 \
  pg_dump -U postgres stock_prod > "$BACKUP_DIR/postgres_$DATE.sql"

# Redis backup
echo "Backing up Redis..."
docker exec stock-analyzer-redis-1 redis-cli --rdb - > $BACKUP_DIR/redis_$DATE.rdb

# MLflow artifacts backup
echo "Backing up MLflow artifacts..."
tar -czf $BACKUP_DIR/mlflow_$DATE.tar.gz /mlflow

# Upload to cloud storage (AWS S3 example)
if [ -n "$AWS_ACCESS_KEY_ID" ]; then
    echo "Uploading to S3..."
    aws s3 cp $BACKUP_DIR/postgres_$DATE.sql s3://stock-analyzer-backups/database/
    aws s3 cp $BACKUP_DIR/redis_$DATE.rdb s3://stock-analyzer-backups/redis/
    aws s3 cp $BACKUP_DIR/mlflow_$DATE.tar.gz s3://stock-analyzer-backups/mlflow/
fi

# Clean up old backups
echo "Cleaning up old backups..."
find $BACKUP_DIR -name "*.sql" -mtime +$RETENTION_DAYS -delete
find $BACKUP_DIR -name "*.rdb" -mtime +$RETENTION_DAYS -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +$RETENTION_DAYS -delete

echo "Backup completed successfully!"