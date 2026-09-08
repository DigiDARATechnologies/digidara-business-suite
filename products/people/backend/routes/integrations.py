"""Tenant admin metadata endpoints. No secret submission or provider execution."""
import logging
from functools import wraps

import mysql.connector
from flask import Blueprint, g, jsonify, request

from authorization import require_permission
from db import get_db_connection
from services import integration_config as service
from services.audit_service import close_safely, write_audit

integrations_bp = Blueprint('integrations', __name__)
logger = logging.getLogger(__name__)


def configuration_endpoint(function):
    @wraps(function)
    def wrapped(**kwargs):
        conn = None
        try:
            conn = get_db_connection()
            data, status, action, resource_id = function(conn, **kwargs)
            conn.commit()
            if action:
                try:
                    # Fixed action + numeric ID only. Never audit submitted metadata.
                    write_audit(action,'tenant_integration',resource_id)
                except Exception:
                    logger.warning('integration_audit_unavailable')
            return jsonify(success=True,data=data), status
        except service.IntegrationError as error:
            return jsonify(success=False,code=error.code), error.status
        except mysql.connector.IntegrityError:
            return jsonify(success=False,code='CONFIGURATION_CONFLICT'),409
        except Exception:
            logger.warning('integration_configuration_unavailable')
            return jsonify(success=False,code='CONFIGURATION_UNAVAILABLE'),503
        finally:
            if conn is not None:
                try:
                    conn.rollback()
                except Exception:
                    logger.warning('integration_rollback_unavailable')
            close_safely(conn)
    return wrapped


@integrations_bp.route('', methods=['GET','POST'])
@require_permission('integrations.manage')
@configuration_endpoint
def configurations(conn):
    if request.method == 'GET':
        return service.list_integrations(conn,g.tenant_id),200,None,None
    identifier = service.save_integration(conn,g.tenant_id,g.user_id,request.get_json(silent=True))
    return service.public_integration(service.integration(conn,g.tenant_id,identifier)),201,'integration.created',identifier


@integrations_bp.route('/<int:integration_id>', methods=['GET','PATCH'])
@require_permission('integrations.manage')
@configuration_endpoint
def configuration(conn,integration_id):
    if request.method == 'GET':
        return service.public_integration(service.integration(conn,g.tenant_id,integration_id)),200,None,None
    service.save_integration(conn,g.tenant_id,g.user_id,request.get_json(silent=True),integration_id)
    return service.public_integration(service.integration(conn,g.tenant_id,integration_id)),200,'integration.updated',integration_id


@integrations_bp.route('/<int:integration_id>/destinations', methods=['GET','POST'])
@require_permission('integrations.manage')
@configuration_endpoint
def destinations(conn,integration_id):
    if request.method == 'GET':
        return service.list_destinations(conn,g.tenant_id,integration_id),200,None,None
    identifier = service.save_destination(conn,g.tenant_id,g.user_id,integration_id,request.get_json(silent=True))
    data = next(row for row in service.list_destinations(conn,g.tenant_id,integration_id) if row['id']==identifier)
    return data,201,'integration.destination_created',identifier


@integrations_bp.route('/<int:integration_id>/destinations/<int:destination_id>', methods=['PATCH'])
@require_permission('integrations.manage')
@configuration_endpoint
def destination(conn,integration_id,destination_id):
    service.save_destination(conn,g.tenant_id,g.user_id,integration_id,request.get_json(silent=True),destination_id)
    data = next(row for row in service.list_destinations(conn,g.tenant_id,integration_id) if row['id']==destination_id)
    return data,200,'integration.destination_updated',destination_id


@integrations_bp.route('/<int:integration_id>/mappings', methods=['GET','POST'])
@require_permission('integrations.manage')
@configuration_endpoint
def integration_mappings(conn, integration_id):
    from services import integration_mappings as mappings
    if request.method == 'GET':
        return mappings.list_mappings(conn,g.tenant_id,integration_id),200,None,None
    identifier = mappings.save_mapping(conn,g.tenant_id,g.user_id,integration_id,request.get_json(silent=True))
    data = next(row for row in mappings.list_mappings(conn,g.tenant_id,integration_id) if row['id']==identifier)
    return data,201,'integration.mapping_created',identifier


@integrations_bp.route('/<int:integration_id>/mappings/<int:mapping_id>', methods=['PATCH'])
@require_permission('integrations.manage')
@configuration_endpoint
def integration_mapping(conn, integration_id, mapping_id):
    from services import integration_mappings as mappings
    mappings.save_mapping(conn,g.tenant_id,g.user_id,integration_id,request.get_json(silent=True),mapping_id)
    data = next(row for row in mappings.list_mappings(conn,g.tenant_id,integration_id) if row['id']==mapping_id)
    return data,200,'integration.mapping_updated',mapping_id


@integrations_bp.route('/<int:integration_id>/deliveries', methods=['GET'])
@require_permission('integrations.manage')
@configuration_endpoint
def deliveries(conn, integration_id):
    from services.delivery_security import list_deliveries
    return list_deliveries(conn,g.tenant_id,integration_id),200,None,None
