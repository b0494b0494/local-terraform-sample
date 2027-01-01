"""
Database endpoints
"""
from flask import Blueprint, jsonify, request
from typing import Tuple
from flask import Response
from psycopg2.extras import RealDictCursor
import logging

from app import database
from auth_pkg import require_auth

logger = logging.getLogger(__name__)

# Get database utilities
get_db_connection = database.get_db_connection
return_db_connection = database.return_db_connection
DatabaseConnection = database.DatabaseConnection

db_bp = Blueprint('db', __name__)

ALLOWED_QUERIES = {
    'now': 'SELECT NOW() AS current_time',
    'api_key_count': 'SELECT COUNT(*) AS total FROM api_keys',
}


@db_bp.route('/db/status')
def db_status() -> Tuple[Response, int]:
    """Database connection status"""
    if database.db_pool is None:
        return jsonify({
            'status': 'not_configured',
            'message': 'Database not configured'
        }), 200
    
    conn = get_db_connection()
    if conn is None:
        return jsonify({
            'status': 'error',
            'message': 'Failed to get database connection'
        }), 500
    
    try:
        cur = conn.cursor()
        cur.execute("SELECT version();")
        version = cur.fetchone()[0]
        cur.close()
        return_db_connection(conn)
        
        return jsonify({
            'status': 'connected',
            'version': version.split(',')[0]  # PostgreSQL version
        }), 200
    except Exception as e:
        logger.error(f"Database status check failed: {e}")
        return jsonify({
            'status': 'error',
            'message': 'Database status check failed'
        }), 500


@db_bp.route('/db/query', methods=['POST'])
@require_auth(jwt_required=True, roles=['admin'])
def db_query() -> Tuple[Response, int]:
    """Run a named, predefined query (client-supplied SQL is never executed)"""
    data = request.get_json(silent=True) or {}
    sql = ALLOWED_QUERIES.get(str(data.get('name', 'now')))
    if sql is None or 'query' in data:
        return jsonify({
            'status': 'error',
            'message': f'Only named queries are allowed: {sorted(ALLOWED_QUERIES)}'
        }), 400

    if database.db_pool is None:
        return jsonify({'status': 'error', 'message': 'Database not configured'}), 503

    try:
        with DatabaseConnection() as conn:
            if conn is None:
                return jsonify({'status': 'error', 'message': 'Failed to get database connection'}), 500
            cur = conn.cursor(cursor_factory=RealDictCursor)
            try:
                cur.execute(sql)
                results = cur.fetchall()
            finally:
                cur.close()
                conn.rollback()
            return jsonify({'status': 'success', 'results': [dict(row) for row in results]}), 200
    except Exception as e:
        logger.error(f"Database query failed: {e}")
        return jsonify({'status': 'error', 'message': 'Database query failed'}), 500
