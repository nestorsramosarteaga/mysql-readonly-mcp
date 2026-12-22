# MySQL MCP Server

Servidor MCP para consultar bases de datos MySQL desde OpenCode, VSCode, Claude y otros clientes compatibles.

## Herramientas Disponibles

El servidor expone 3 herramientas:

| Herramienta | Descripción |
|-------------|-------------|
| `list_tables` | Lista todas las tablas de la base de datos configurada |
| `describe_table` | Devuelve la estructura (columnas, tipos, nullabilidad) de una tabla específica |
| `run_query` | Ejecuta queries SELECT (solo lectura) y devuelve resultados en JSON |

> **Nota de seguridad**: Solo se permiten queries SELECT, con tres barreras:
>
> 1. **Usuario de MySQL con solo `SELECT`** (la principal, la configuras tú en el paso 2).
> 2. Sesión `READ ONLY`: MySQL rechaza escrituras en tablas, pero **no** impide `SELECT ... INTO OUTFILE`, que depende del permiso `FILE`.
> 3. Filtro en el código, que rechaza escrituras, sentencias múltiples y comentarios ejecutables (`/*! ... */`).
>
> No uses `root`: tiene el permiso `FILE` y anula la primera barrera.

## Instalación

### Paso 1: Clonar y configurar dependencias

```bash
git clone https://github.com/nestorsramosarteaga/mysql-readonly-mcp.git
cd mysql-readonly-mcp
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Paso 2: Crear un usuario de solo lectura

```sql
CREATE USER 'mcp_readonly'@'%' IDENTIFIED BY 'yourpassword';
GRANT SELECT ON mydb.* TO 'mcp_readonly'@'%';
```

Si MySQL corre en tu misma máquina, cambia `'%'` por `'localhost'`.

### Paso 3: Configurar variables de entorno

```bash
cp .env.example .env
```

Editar `.env` con tus credenciales:

```bash
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DATABASE=mydb
MYSQL_USER=mcp_readonly
MYSQL_PASSWORD=yourpassword
MYSQL_POOL_SIZE=5
```

### Paso 4: Verificar que el servidor arranca

```bash
.venv/bin/python server.py </dev/null
```

## Configuración por Cliente

### OpenCode (recomendado por proyecto)

Registrar el MCP desde el directorio de tu proyecto:

```bash
cd ~/tu-proyecto

opencode mcp add mysql \
  --env MYSQL_HOST=localhost \
  --env MYSQL_PORT=3306 \
  --env MYSQL_DATABASE=mydb \
  --env MYSQL_USER=mcp_readonly \
  --env MYSQL_PASSWORD=yourpassword \
  --env MYSQL_POOL_SIZE=5 \
  -- /ruta/al/mysql-readonly-mcp/.venv/bin/python /ruta/al/mysql-readonly-mcp/server.py
```

Verificar conexión:

```bash
opencode mcp list
```

### VSCode

Editar `~/.config/Code/User/mcp.json`:

```json
{
  "servers": {
    "mysql": {
      "command": "/ruta/al/mysql-readonly-mcp/.venv/bin/python",
      "args": ["/ruta/al/mysql-readonly-mcp/server.py"],
      "env": {
        "MYSQL_HOST": "localhost",
        "MYSQL_PORT": "3306",
        "MYSQL_DATABASE": "mydb",
        "MYSQL_USER": "mcp_readonly",
        "MYSQL_PASSWORD": "yourpassword",
        "MYSQL_POOL_SIZE": "5"
      }
    }
  }
}
```

### Claude Desktop

Editar `~/.claude.json`:

```json
{
  "mcpServers": {
    "mysql": {
      "type": "stdio",
      "command": "/ruta/al/mysql-readonly-mcp/.venv/bin/python",
      "args": ["/ruta/al/mysql-readonly-mcp/server.py"],
      "env": {
        "MCP_SERVER_NAME": "mysql",
        "MYSQL_HOST": "localhost",
        "MYSQL_PORT": "3306",
        "MYSQL_DATABASE": "mydb",
        "MYSQL_USER": "mcp_readonly",
        "MYSQL_PASSWORD": "yourpassword",
        "MYSQL_POOL_SIZE": "5"
      }
    }
  }
}
```

### Cursor

Editar `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "mysql": {
      "command": "/ruta/al/mysql-readonly-mcp/.venv/bin/python",
      "args": ["/ruta/al/mysql-readonly-mcp/server.py"],
      "env": {
        "MYSQL_HOST": "localhost",
        "MYSQL_PORT": "3306",
        "MYSQL_DATABASE": "mydb",
        "MYSQL_USER": "mcp_readonly",
        "MYSQL_PASSWORD": "yourpassword",
        "MYSQL_POOL_SIZE": "5"
      }
    }
  }
}
```

## Ejemplos de Uso

Una vez conectado, puedes consultar tu base de datos:

```
lista las tablas de la base de datos
```

```
describe la estructura de la tabla users
```

```
SELECT id, name, email FROM users WHERE active = 1 LIMIT 10
```

```
SELECT p.name, p.price, c.name as category 
FROM products p 
JOIN categories c ON p.category_id = c.id 
WHERE p.price > 50
```

> **Consejo**: si una tabla tiene columnas JSON muy extensas, no las incluyas completas; extrae solo los campos que necesites.

## Notas Técnicas

- El servidor usa `mcp 2.x` (`MCPServer`)
- Conexiones con pool via `aiomysql`
- Sesión `READ ONLY` en cada conexión
- El límite por defecto es 100 filas (configurable en `run_query`)

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Licencia

[MIT](LICENSE)
