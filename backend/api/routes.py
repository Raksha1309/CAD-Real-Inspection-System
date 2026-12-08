"""REST API endpoints exposing CAD-Real Inspection System without modifying pipeline logic."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

from backend.schemas.inspection import (
    ComponentListResponse,
    DatasetListResponse,
    HealthResponse,
    InspectionDetailResponse,
    InspectionImageMapSchema,
    InspectionSummarySchema,
    JobStatusResponse,
    ReportDetailResponse,
)
from backend.services.inspection_service import InspectionBackendService, get_default_service

router = APIRouter(prefix="/api", tags=["CADVISION AI"])


@router.get("/health", response_model=HealthResponse)
def api_health(svc: InspectionBackendService = Depends(get_default_service)) -> HealthResponse:
    return svc.get_health()


@router.get("/datasets", response_model=DatasetListResponse)
def api_datasets(svc: InspectionBackendService = Depends(get_default_service)) -> DatasetListResponse:
    try:
        return svc.list_datasets()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/inspections", response_model=list[InspectionSummarySchema])
def api_list_inspections(
    svc: InspectionBackendService = Depends(get_default_service),
) -> list[InspectionSummarySchema]:
    return svc.list_inspections()


@router.post("/inspections", response_model=JobStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def api_create_inspection(
    group_name: str = Form(...),
    existing_image_name: str | None = Form(default=None),
    async_mode: bool = Form(default=True),
    file: UploadFile | None = File(default=None),
    svc: InspectionBackendService = Depends(get_default_service),
) -> JobStatusResponse:
    upload_bytes: bytes | None = None
    upload_name: str | None = None
    if file is not None and file.filename:
        upload_bytes = await file.read()
        upload_name = file.filename

    try:
        return svc.start_inspection_job(
            group_name=group_name,
            existing_image_name=existing_image_name,
            upload_bytes=upload_bytes,
            upload_filename=upload_name,
            async_mode=async_mode,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def api_get_job(
    job_id: str,
    svc: InspectionBackendService = Depends(get_default_service),
) -> JobStatusResponse:
    try:
        return svc.get_job_status(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/inspections/{inspection_id}", response_model=InspectionDetailResponse)
def api_get_inspection(
    inspection_id: str,
    svc: InspectionBackendService = Depends(get_default_service),
) -> InspectionDetailResponse:
    try:
        return svc.get_inspection_detail(inspection_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/inspections/{inspection_id}/components", response_model=ComponentListResponse)
def api_get_components(
    inspection_id: str,
    status_filter: list[str] | None = Query(default=None, alias="status"),
    search: str = Query(default=""),
    sort_by: str = Query(default="stencil_value"),
    sort_dir: Literal["asc", "desc"] = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    svc: InspectionBackendService = Depends(get_default_service),
) -> ComponentListResponse:
    try:
        return svc.get_components(
            inspection_id=inspection_id,
            statuses=status_filter,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=page,
            page_size=page_size,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/inspections/{inspection_id}/components/{stencil_value}/roi/{kind}")
def api_get_component_roi(
    inspection_id: str,
    stencil_value: int,
    kind: Literal["cad", "mask", "physical"],
    svc: InspectionBackendService = Depends(get_default_service),
) -> Response:
    try:
        png_bytes = svc.render_component_roi_bytes(inspection_id, stencil_value, kind)
        return Response(content=png_bytes, media_type="image/png")
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/inspections/{inspection_id}/images", response_model=InspectionImageMapSchema)
def api_list_inspection_images(
    inspection_id: str,
    svc: InspectionBackendService = Depends(get_default_service),
) -> InspectionImageMapSchema:
    try:
        return svc.get_image_map(inspection_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/inspections/{inspection_id}/images/{kind}")
def api_get_inspection_image(
    inspection_id: str,
    kind: Literal[
        "physical",
        "cad_reference",
        "original_mask",
        "aligned_overlay",
        "annotated",
        "alignment_diagnostic",
    ],
    opacity: float = Query(default=0.38, ge=0.0, le=1.0),
    edges: bool = Query(default=True),
    download: bool = Query(default=False),
    svc: InspectionBackendService = Depends(get_default_service),
) -> Response:
    try:
        data, fname = svc.render_image_bytes(
            inspection_id=inspection_id,
            kind=kind,
            opacity=opacity,
            show_edges=edges,
        )
        headers = (
            {"Content-Disposition": f'attachment; filename="{fname}"'}
            if download
            else {}
        )
        return Response(content=data, media_type="image/png", headers=headers)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/reports/{inspection_id}", response_model=ReportDetailResponse)
def api_get_report(
    inspection_id: str,
    svc: InspectionBackendService = Depends(get_default_service),
) -> ReportDetailResponse:
    try:
        return svc.get_report_detail(inspection_id)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/reports/{inspection_id}/csv")
def api_download_report_csv(
    inspection_id: str,
    svc: InspectionBackendService = Depends(get_default_service),
) -> FileResponse:
    try:
        p = svc.get_report_csv_path(inspection_id)
        return FileResponse(path=p, media_type="text/csv", filename=p.name)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/reports/{inspection_id}/pdf")
def api_download_report_pdf(
    inspection_id: str,
    svc: InspectionBackendService = Depends(get_default_service),
) -> FileResponse:
    try:
        p = svc.generate_report_pdf_path(inspection_id)
        return FileResponse(path=p, media_type="application/pdf", filename=p.name)
    except (KeyError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
