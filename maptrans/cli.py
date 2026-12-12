from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from .models import OCRDocument
from .ocr import run_ocr
from .render import build_pdf
from .translate import TranslationUnavailable, translate_document

app = typer.Typer(no_args_is_help=True, help="Japanese-to-Korean map/document translation.")
console = Console()


@app.command()
def ocr(
    input_pdf: Path,
    output: Path = typer.Option(Path("ocr.json"), "-o", "--output"),
    dpi: int = typer.Option(220, min=100, max=600),
):
    """Run Japanese OCR and save text regions with coordinates."""
    doc = run_ocr(input_pdf, dpi)
    output.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
    console.print(f"[green]OCR saved:[/green] {output} ({sum(map(len, doc.pages))} regions)")


@app.command()
def translate(
    input_json: Path,
    output: Path = typer.Option(Path("translations.json"), "-o", "--output"),
    engine: str = typer.Option("deepl", help="deepl, hybrid, or local"),
):
    """Translate OCR JSON into Korean."""
    doc = OCRDocument.model_validate_json(input_json.read_text(encoding="utf-8"))
    try:
        translate_document(doc, engine)
    except TranslationUnavailable as exc:
        raise typer.BadParameter(str(exc)) from exc
    output.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
    console.print(f"[green]Translations saved:[/green] {output}")


@app.command()
def build(
    input_pdf: Path,
    translations_json: Path,
    output: Path = typer.Option(Path("translated.pdf"), "-o", "--output"),
    font: str = typer.Option(None, "--font", help="Path to Korean TTF/OTF font."),
):
    """Replace recognized Japanese regions and build a translated PDF."""
    doc = OCRDocument.model_validate_json(translations_json.read_text(encoding="utf-8"))
    build_pdf(input_pdf, doc, output, font)
    console.print(f"[green]PDF created:[/green] {output}")


@app.command()
def run(
    input_pdf: Path,
    output: Path = typer.Option(Path("translated.pdf"), "-o", "--output"),
    dpi: int = typer.Option(220, min=100, max=600),
    engine: str = typer.Option("deepl", help="deepl, hybrid, or local"),
    font: str = typer.Option(None, "--font"),
):
    """Run OCR, translation, and PDF generation."""
    console.print("[cyan]1/3 OCR...[/cyan]")
    doc = run_ocr(input_pdf, dpi)
    console.print(f"Detected {sum(map(len, doc.pages))} text regions.")
    console.print("[cyan]2/3 Translation...[/cyan]")
    try:
        translate_document(doc, engine)
    except TranslationUnavailable as exc:
        raise typer.BadParameter(str(exc)) from exc
    sidecar = output.with_suffix(".translations.json")
    sidecar.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
    console.print("[cyan]3/3 PDF generation...[/cyan]")
    build_pdf(input_pdf, doc, output, font, dpi)
    console.print(f"[bold green]Done:[/bold green] {output}")
    console.print(f"Review data: {sidecar}")


@app.command()
def review(input_json: Path):
    """Print OCR text and Korean translations for manual checking."""
    doc = OCRDocument.model_validate_json(input_json.read_text(encoding="utf-8"))
    table = Table("Page", "ID", "Japanese", "Korean", "Confidence")
    for page_number, regions in enumerate(doc.pages, 1):
        for region in regions:
            table.add_row(
                str(page_number),
                str(region.id),
                region.text,
                region.translation,
                f"{region.confidence:.2f}" if region.confidence is not None else "-",
            )
    console.print(table)


if __name__ == "__main__":
    app()
