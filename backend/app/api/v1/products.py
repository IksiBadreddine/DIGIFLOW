from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.documents.schemas import Domain
from app.modules.products.schemas import (
    AttributeDefinitionCreate,
    AttributeDefinitionList,
    AttributeDefinitionOut,
    AttributeDefinitionUpdate,
    ProductCategoryCreate,
    ProductCategoryList,
    ProductCategoryOut,
    ProductCategoryUpdate,
    ProductCreate,
    ProductDocumentCreate,
    ProductDocumentOut,
    ProductList,
    ProductOut,
    ProductSpecificationOut,
    ProductStatus,
    ProductUpdate,
    SpecificationEvidenceCreate,
    SpecificationEvidenceOut,
    SpecificationValue,
)
from app.modules.products.service import ProductService

products_router = APIRouter(prefix="/products", tags=["products"])
manufacturer_products_router = APIRouter(tags=["products"])
categories_router = APIRouter(prefix="/product-categories", tags=["product-categories"])
attributes_router = APIRouter(prefix="/attribute-definitions", tags=["attribute-definitions"])


def service(db: Session = Depends(get_db)) -> ProductService:
    return ProductService(db)


@categories_router.post("", response_model=ProductCategoryOut, status_code=201)
def create_category(data: ProductCategoryCreate, request: Request, svc: ProductService = Depends(service)):
    return svc.create_category(data, getattr(request.state, "request_id", None))


@categories_router.get("", response_model=ProductCategoryList)
def list_categories(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str = Query("active", pattern="^(active|archived)$"),
    domain: Domain | None = None,
    search: str | None = None,
    svc: ProductService = Depends(service),
):
    return svc.list_categories(limit, offset, status=status, domain=domain.value if domain else None, search=search)


@categories_router.get("/{category_id}", response_model=ProductCategoryOut)
def get_category(category_id: str, svc: ProductService = Depends(service)):
    result = svc.repo.category(category_id)
    if not result:
        from app.core.errors import NotFoundAppError

        raise NotFoundAppError("Catégorie introuvable")
    from app.modules.products.service import _category_out

    return _category_out(result)


@categories_router.patch("/{category_id}", response_model=ProductCategoryOut)
def update_category(
    category_id: str, data: ProductCategoryUpdate, request: Request, svc: ProductService = Depends(service)
):
    return svc.update_category(category_id, data, getattr(request.state, "request_id", None))


@categories_router.post("/{category_id}/archive", response_model=ProductCategoryOut)
def archive_category(category_id: str, request: Request, svc: ProductService = Depends(service)):
    return svc.archive_category(category_id, getattr(request.state, "request_id", None))


@attributes_router.post("", response_model=AttributeDefinitionOut, status_code=201)
def create_attribute(data: AttributeDefinitionCreate, request: Request, svc: ProductService = Depends(service)):
    return svc.create_definition(data, getattr(request.state, "request_id", None))


@attributes_router.get("", response_model=AttributeDefinitionList)
def list_attributes(
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    category_id: str | None = None,
    search: str | None = None,
    svc: ProductService = Depends(service),
):
    return svc.list_definitions(limit, offset, category_id=category_id, search=search)


@attributes_router.get("/{definition_id}", response_model=AttributeDefinitionOut)
def get_attribute(definition_id: str, svc: ProductService = Depends(service)):
    result = svc.repo.definition(definition_id)
    if not result:
        from app.core.errors import NotFoundAppError

        raise NotFoundAppError("Définition introuvable")
    from app.modules.products.service import _definition_out

    return _definition_out(result)


@attributes_router.patch("/{definition_id}", response_model=AttributeDefinitionOut)
def update_attribute(
    definition_id: str, data: AttributeDefinitionUpdate, request: Request, svc: ProductService = Depends(service)
):
    return svc.update_definition(definition_id, data, getattr(request.state, "request_id", None))


@products_router.post("", response_model=ProductOut, status_code=201)
def create_product(data: ProductCreate, request: Request, svc: ProductService = Depends(service)):
    return svc.create(data, getattr(request.state, "request_id", None))


@products_router.get("", response_model=ProductList)
def list_products(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: ProductStatus = Query(ProductStatus.ACTIVE),
    manufacturer_id: str | None = None,
    category_id: str | None = None,
    domain: Domain | None = None,
    search: str | None = None,
    svc: ProductService = Depends(service),
):
    return svc.list(
        limit,
        offset,
        status=status.value,
        manufacturer_id=manufacturer_id,
        category_id=category_id,
        domain=domain.value if domain else None,
        search=search,
    )


@products_router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: str, svc: ProductService = Depends(service)):
    return svc.get(product_id)


@products_router.patch("/{product_id}", response_model=ProductOut)
def update_product(product_id: str, data: ProductUpdate, request: Request, svc: ProductService = Depends(service)):
    return svc.update(product_id, data, getattr(request.state, "request_id", None))


@products_router.post("/{product_id}/archive", response_model=ProductOut)
def archive_product(product_id: str, request: Request, svc: ProductService = Depends(service)):
    return svc.archive(product_id, getattr(request.state, "request_id", None))


@products_router.post(
    "/{product_id}/specifications/{definition_id}", response_model=ProductSpecificationOut, status_code=201
)
def add_specification(
    product_id: str,
    definition_id: str,
    data: SpecificationValue,
    request: Request,
    svc: ProductService = Depends(service),
):
    return svc.add_specification(product_id, definition_id, data, getattr(request.state, "request_id", None))


@products_router.patch("/{product_id}/specifications/{specification_id}", response_model=ProductSpecificationOut)
def update_specification(
    product_id: str,
    specification_id: str,
    data: SpecificationValue,
    request: Request,
    svc: ProductService = Depends(service),
):
    return svc.update_specification(product_id, specification_id, data, getattr(request.state, "request_id", None))


@products_router.get("/{product_id}/specifications", response_model=list[ProductSpecificationOut])
def list_specifications(product_id: str, svc: ProductService = Depends(service)):
    return svc.get(product_id).specifications


@products_router.post("/{product_id}/documents", response_model=ProductDocumentOut, status_code=201)
def add_document(
    product_id: str,
    data: ProductDocumentCreate,
    request: Request,
    svc: ProductService = Depends(service),
):
    return svc.add_document(product_id, data, getattr(request.state, "request_id", None))


@products_router.get("/{product_id}/documents", response_model=list[ProductDocumentOut])
def list_documents(product_id: str, svc: ProductService = Depends(service)):
    return svc.documents(product_id)


@products_router.post(
    "/{product_id}/specifications/{specification_id}/evidence",
    response_model=SpecificationEvidenceOut,
    status_code=201,
)
def add_evidence(
    product_id: str,
    specification_id: str,
    data: SpecificationEvidenceCreate,
    request: Request,
    svc: ProductService = Depends(service),
):
    return svc.add_evidence(product_id, specification_id, data, getattr(request.state, "request_id", None))


@manufacturer_products_router.get("/manufacturers/{manufacturer_id}/products", response_model=ProductList)
def list_manufacturer_products(
    manufacturer_id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: ProductStatus = Query(ProductStatus.ACTIVE),
    svc: ProductService = Depends(service),
):
    if not svc.repo.manufacturer(manufacturer_id):
        from app.core.errors import NotFoundAppError

        raise NotFoundAppError("Fabricant introuvable")
    return svc.list(limit, offset, status=status.value, manufacturer_id=manufacturer_id)
