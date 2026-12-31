"""The care team's work list, call plans, and exports.

Operator key only: the voice agent can use none of these.
"""

from flask import Blueprint, current_app, jsonify, request

from app.db import get_db
from app.services import fhir_service, glucose_service, review_service, schedule_service
from app.services.family_service import parse_as_of
from app.validation import read_json_object

bp = Blueprint("care_team", __name__)


@bp.get("/api/v1/patients/<patient_id>/work-list")
def get_work_list(patient_id: str):
    return jsonify(review_service.work_list(get_db(), patient_id))


@bp.post("/api/v1/patients/<patient_id>/review")
def post_review(patient_id: str):
    as_of = parse_as_of(request.args.get("as_of"))
    return jsonify(review_service.review_chart(get_db(), patient_id, as_of))


@bp.post("/api/v1/patients/<patient_id>/care-events/<event_id>/status")
def post_event_status(patient_id: str, event_id: str):
    return jsonify(
        review_service.set_event_status(get_db(), patient_id, event_id, read_json_object())
    )


@bp.get("/api/v1/patients/<patient_id>/watch-rules")
def get_watch_rules(patient_id: str):
    return jsonify(review_service.watch_rules(get_db(), patient_id))


@bp.put("/api/v1/patients/<patient_id>/watch-rules")
def put_watch_rules(patient_id: str):
    return jsonify(review_service.set_watch_rules(get_db(), patient_id, read_json_object()))


@bp.get("/api/v1/patients/<patient_id>/call-plans")
def get_call_plans(patient_id: str):
    enabled = current_app.config["SCHEDULED_CALLS_ENABLED"]
    return jsonify(schedule_service.call_plans(get_db(), patient_id, enabled=enabled))


@bp.put("/api/v1/patients/<patient_id>/call-plans")
def put_call_plan(patient_id: str):
    schedule_service.save_plan(get_db(), patient_id, read_json_object())
    return get_call_plans(patient_id)


@bp.get("/api/v1/patients/<patient_id>/glucose-summary")
def get_glucose_summary(patient_id: str):
    as_of = parse_as_of(request.args.get("as_of"))
    return jsonify(glucose_service.glucose_summary(get_db(), patient_id, as_of))


@bp.get("/api/v1/patients/<patient_id>/fhir")
def get_fhir_bundle(patient_id: str):
    as_of = parse_as_of(request.args.get("as_of"))
    response = jsonify(fhir_service.chart_bundle(get_db(), patient_id, as_of))
    response.mimetype = "application/fhir+json"
    return response
