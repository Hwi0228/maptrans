from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from .models import OCRDocument
from .ocr import run_ocr, validate_single_page_pdf
from .render import build_svg
from .translate import TranslationUnavailable, translate_document

app = typer.Typer(no_args_is_help=True, help="Japanese-to-Korean map/document translation.")
console = Console()


def _validate_pdf(path: Path) -> None:
    try:
        validate_single_page_pdf(path)
    except (ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc), param_hint="input_pdf") from exc


def _print_render_report(report) -> None:
    if report.unmatched_region_ids:
        ids = ", ".join(str(value) for value in report.unmatched_region_ids[:12])
        suffix = " ..." if len(report.unmatched_region_ids) > 12 else ""
        console.print(
            "[yellow]Warning:[/yellow] "
            f"{len(report.unmatched_region_ids)} OCR region(s) could not be matched "
            f"to native PDF text (IDs: {ids}{suffix}). "
            "Scanned or outlined text may remain untranslated."
        )


@app.command()
def ocr(
    input_pdf: Path,
    output: Path = typer.Option(Path("ocr.json"), "-o", "--output"),
    dpi: int = typer.Option(220, min=100, max=600),
):
    """Run Japanese OCR on a single-page PDF and save text regions with coordinates."""
    _validate_pdf(input_pdf)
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
    output: Path = typer.Option(Path("translated.svg"), "-o", "--output"),
    font: str = typer.Option(None, "--font", help="Path to Korean TTF/OTF font."),
):
    """Build a vector-preserving translated SVG from a single-page PDF and OCR JSON."""
    _validate_pdf(input_pdf)
    doc = OCRDocument.model_validate_json(translations_json.read_text(encoding="utf-8"))
    report = build_svg(input_pdf, doc, output, font)
    console.print(f"[green]SVG created:[/green] {output}")
    _print_render_report(report)


@app.command()
def run(
    input_pdf: Path,
    output: Path = typer.Option(Path("translated.svg"), "-o", "--output"),
    dpi: int = typer.Option(220, min=100, max=600),
    engine: str = typer.Option("deepl", help="deepl, hybrid, or local"),
    font: str = typer.Option(None, "--font"),
):
    """Run OCR, translation, and vector-preserving SVG generation."""
    _validate_pdf(input_pdf)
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
    console.print("[cyan]3/3 Vector SVG generation...[/cyan]")
    report = build_svg(input_pdf, doc, output, font, dpi)
    console.print(f"[bold green]Done:[/bold green] {output}")
    console.print(f"Review data: {sidecar}")
    _print_render_report(report)


if __name__ == "__main__":
    app()
