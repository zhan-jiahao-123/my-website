#!/bin/bash

# 配置变量
BACKUP_DIR="/home/ubuntu/my-website/backups"  # 备份文件存放的目录
CONTAINER_NAME="app-mysql"                    # MySQL 容器的名字
DB_USER="root"                                # 数据库用户名
DB_PASS="rootpassword123"                     # 数据库密码（对应你的配置）
DB_NAME="TestDB"                              # 数据库名
DATE=$(date +%Y%m%d_%H%M%S)                   # 获取当前时间戳

# 如果备份目录不存在，则自动创建
mkdir -p $BACKUP_DIR

# 1. 在容器内执行 mysqldump 导出 SQL 文件，并保存到宿主机
docker exec -i $CONTAINER_NAME mysqldump -u$DB_USER -p$DB_PASS $DB_NAME > "$BACKUP_DIR/db_backup_$DATE.sql"

# 2. 对生成的 SQL 文件进行打包压缩（节省磁盘空间）
tar -zcvf "$BACKUP_DIR/db_backup_$DATE.tar.gz" "$BACKUP_DIR/db_backup_$DATE.sql"

# 3. 删除未压缩的原始 sql 文件，只留压缩包
rm "$BACKUP_DIR/db_backup_$DATE.sql"

# 4. 清理策略：自动删除 7 天前的旧备份文件，防止磁盘被撑满
find $BACKUP_DIR -name "db_backup_*.tar.gz" -mtime +7 -delete

echo "数据库备份成功完成！文件名: db_backup_$DATE.tar.gz"
