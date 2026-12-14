from io import BytesIO
from typing import Any

from django.template.loader import render_to_string
from django.template.response import TemplateResponse
from xhtml2pdf import pisa
from xhtml2pdf.config.resources import ResourceAccessPolicy

# Semua gambar PDF SimLahan berupa data URI (logo, kop, QR, tanda tangan,
# sketsa). Dokumen tidak boleh mengambil apa pun dari jaringan atau berkas
# lokal, walau teks pengguna ikut dirender (audit OBS-05: SSRF/baca berkas).
PDF_RESOURCE_POLICY = ResourceAccessPolicy(allow_remote=False, base_dir=None)


def create_pdf(html: str, dest, **kwargs):
    """``pisa.CreatePDF`` dengan kebijakan sumber daya tertutup."""
    kwargs.setdefault("encoding", "utf-8")
    return pisa.CreatePDF(
        html, dest=dest, resource_policy=PDF_RESOURCE_POLICY, **kwargs
    )


class PDFGenerationError(Exception):
    pass


def generate_pdf(context: dict[str, Any], template_name: str) -> BytesIO:
    html_source = render_to_string(template_name, context=context)
    output = BytesIO()
    pisa_status = create_pdf(html_source, output)

    if pisa_status.err:
        raise PDFGenerationError("PDF generation failed.")

    output.seek(0)
    return output


class PdfResponse(TemplateResponse):
    def render(self):
        retval = super(PdfResponse, self).render()
        pdf = generate_pdf(self.context_data, self.template_name)
        self.content = pdf.getvalue()
        return retval


class PdfMixin(object):
    content_type = "application/pdf"
    response_class = PdfResponse
