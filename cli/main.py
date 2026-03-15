"""CLI entry point using Click + Rich."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table

console = Console()


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        handlers=[RichHandler(console=console, show_path=False, markup=True)],
    )
    # Quieten noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("anthropic").setLevel(logging.WARNING)


@click.group()
def cli() -> None:
    """Questionnaire Intelligence Analysis System powered by Claude."""


@cli.command("run")
@click.option("--input", "-i", "input_path", required=True, help="Path to input JSON or CSV file")
@click.option("--output", "-o", "output_path", default="data/output/results.json", show_default=True, help="Path for the results JSON output file")
@click.option("--min-score", default=None, type=float, help="Override minimum valid score threshold (0.0–1.0)")
@click.option("--filter-topic", default=None, help="Only keep questionnaires matching this topic (case-insensitive)")
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
def run_pipeline(
    input_path: str,
    output_path: str,
    min_score: float | None,
    filter_topic: str | None,
    verbose: bool,
) -> None:
    """Run the full classification → validation → extraction pipeline."""
    _setup_logging(verbose)

    # Deferred imports so --help is fast
    from core.exceptions import QuestionnaireAnalysisError
    from core.pipeline import Pipeline
    from ioutils.reader import read_file
    from ioutils.writer import write_results

    console.print(Panel.fit("[bold cyan]Questionnaire Intelligence Analysis System[/bold cyan]"))

    # Load input
    try:
        questionnaires = read_file(input_path)
    except QuestionnaireAnalysisError as exc:
        console.print(f"[red]Input error:[/red] {exc}")
        sys.exit(1)

    console.print(f"Loaded [bold]{len(questionnaires)}[/bold] questionnaire(s) from [cyan]{input_path}[/cyan]")

    if filter_topic:
        console.print(f"Topic filter: [yellow]{filter_topic}[/yellow]")
    if min_score is not None:
        console.print(f"Min score override: [yellow]{min_score}[/yellow]")

    # Run pipeline
    pipeline = Pipeline()
    try:
        with console.status("[bold green]Running pipeline…[/bold green]"):
            result = pipeline.run(
                questionnaires,
                min_score=min_score,
                filter_topic=filter_topic,
            )
    except QuestionnaireAnalysisError as exc:
        console.print(f"[red]Pipeline error:[/red] {exc}")
        sys.exit(1)

    # Write outputs
    paths = write_results(questionnaires, result, output_path)

    # Summary table
    table = Table(title="Pipeline Results", show_header=True, header_style="bold magenta")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")

    meta = result.metadata
    ext = result.extraction
    table.add_row("Total questionnaires", str(meta.total_questionnaires))
    table.add_row("Valid (accepted)", str(len(ext.valid_questionnaires)))
    table.add_row("Rejected", str(len(ext.invalid_questionnaires)))
    table.add_row("AI-reviewed (border cases)", str(len(ext.ai_reviewed)))
    table.add_row("Total input tokens", str(meta.total_input_tokens))
    table.add_row("Total output tokens", str(meta.total_output_tokens))
    table.add_row("Elapsed time", f"{meta.elapsed_seconds:.1f}s")
    console.print(table)

    console.print("\n[bold green]Output files:[/bold green]")
    for role, path in paths.items():
        console.print(f"  [dim]{role}:[/dim] {path}")


@cli.command("validate-config")
@click.option("--verbose", "-v", is_flag=True)
def validate_config(verbose: bool) -> None:
    """Check that the API key and settings are valid."""
    _setup_logging(verbose)

    console.print("[bold]Validating configuration…[/bold]")

    try:
        from config.settings import settings  # noqa: PLC0415
    except Exception as exc:
        console.print(f"[red]Settings load error:[/red] {exc}")
        sys.exit(1)

    # Quick connectivity check
    try:
        import anthropic  # noqa: PLC0415
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        # A minimal, cheap call to verify the key works
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=10,
            messages=[{"role": "user", "content": "Hi"}],
        )
        console.print("[green]API key is valid.[/green]")
        console.print(f"Model: [cyan]{settings.claude_model}[/cyan]")
        console.print(f"Batch size: {settings.batch_size}")
        console.print(f"Min valid score: {settings.min_valid_score}")
    except Exception as exc:
        console.print(f"[red]API validation failed:[/red] {exc}")
        sys.exit(1)


if __name__ == "__main__":
    cli()
