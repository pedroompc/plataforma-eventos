#!/bin/bash
# Dá ao usuário da aplicação permissão para criar o banco de TESTES
# (test_gestao_eventos), usado pelo "python manage.py test".
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" <<SQL
GRANT ALL PRIVILEGES ON \`test_gestao_eventos\`.* TO '$MYSQL_USER'@'%';
FLUSH PRIVILEGES;
SQL
