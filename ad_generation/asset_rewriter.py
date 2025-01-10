import base64
import mimetypes
from pathlib import Path
from typing import Optional

import typer
from bs4 import BeautifulSoup


def inline_assets(html_path: Path, assets_dir: Path) -> str:
    """
    Read the HTML file, find any 'src' or 'href' attributes pointing
    to the assets directory, convert those files to base64 data URIs,
    and replace them in the HTML.

    Returns the modified HTML as a string.
    """
    # Read the HTML content
    html_content = html_path.read_text(encoding="utf-8")
    soup = BeautifulSoup(html_content, "html.parser")

    # We will look for tags that can have 'src' or 'href'
    # e.g. img, script, link, audio, video, etc.
    for tag in soup.find_all():
        for attr in ["src", "href"]:
            if tag.has_attr(attr):
                original_value = tag[attr]

                if original_value.startswith("assets/"):
                    asset_path = assets_dir / Path(original_value).name

                    if asset_path.is_file():
                        mime_type, _ = mimetypes.guess_type(asset_path)
                        if not mime_type:
                            # Fallback if mimetype not found
                            mime_type = "application/octet-stream"

                        file_data = asset_path.read_bytes()
                        encoded_data = base64.b64encode(file_data).decode("utf-8")

                        data_uri = f"data:{mime_type};base64,{encoded_data}"

                        tag[attr] = data_uri
                    else:
                        typer.echo(f"Warning: File not found -> {asset_path}")

    return str(soup)


@app.command()
def convert(
    html_file: Path = typer.Argument(..., help="Path to the HTML file"),
    assets_folder: Path = typer.Argument(..., help="Path to the assets directory"),
    output_file: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Optional output file to write updated HTML. If not provided, overwrites the original HTML.",
    ),
):
    """
    Convert all 'assets/' references in the given HTML file to base64 inline data URIs and
    optionally save to a new file or overwrite the original.
    """
    # Inline the assets
    updated_html = inline_assets(html_file, assets_folder)

    # Write to output (either a new file or the same file)
    if output_file:
        output_file.write_text(updated_html, encoding="utf-8")
        typer.echo(f"Updated HTML written to: {output_file}")
    else:
        html_file.write_text(updated_html, encoding="utf-8")
        typer.echo(f"Updated HTML overwritten in: {html_file}")


if __name__ == "__main__":
    app()
