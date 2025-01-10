import base64
import json
import os.path
import re
from datetime import datetime
from pathlib import Path
from typing import Annotated, Optional

import aisuite as ai
from boto3 import client as aws_client
from bs4 import BeautifulSoup
from typer import Typer, Option

client = ai.Client()
s3 = aws_client("s3")

app = Typer(name="generate-ad", help="Generate an ad from a template and assets.")


def get_computer_name():
    if os.path.exists("./.host"):
        with open("./.host", "r") as f:
            return f.read().strip()
    else:
        # read from input + save
        computer_name = input("Enter computer name: ")
        with open("./.host", "w+") as f:
            f.write(computer_name)
        return computer_name


def inline_assets(html_code, asset_dir):
    """
    Fully inline assets referenced in HTML, CSS, or JavaScript by replacing their paths
    with base64 encoded content.

    Parameters:
        html_code (str): The input HTML code.
        asset_dir (str): The asset directory to locate and inline assets.

    Returns:
        str: The updated HTML code with inlined assets.
    """

    soup = BeautifulSoup(html_code, "html.parser")

    def encode_file(file_path):
        """Encode the file as base64."""
        try:
            with open(file_path, "rb") as f:
                data = f.read()
                mime_type = "image/png" if file_path.endswith(".png") else "text/plain"
                return (
                    f"data:{mime_type};base64,{base64.b64encode(data).decode('utf-8')}"
                )
        except Exception as e:
            print(f"Error encoding {file_path}: {e}")
            return None

    def replace_asset_references(content, pattern):
        """Replace asset references in content with base64 encoded data."""
        matches = re.findall(pattern, content)
        for match in matches:
            if match.startswith(f"./{asset_dir}") or match.startswith(f"{asset_dir}"):
                asset_name = os.path.basename(match)
                file_path = os.path.join(asset_dir, asset_name)
                encoded_data = encode_file(file_path)
                if encoded_data:
                    content = content.replace(match, encoded_data)
        return content

    # Inline images in <img> tags
    for tag in soup.find_all("img"):
        if tag.get("src"):
            src = tag["src"]
            if src.startswith(f"./{asset_dir}") or src.startswith(f"{asset_dir}"):
                file_path = os.path.join(asset_dir, os.path.basename(src))
                encoded_data = encode_file(file_path)
                if encoded_data:
                    tag["src"] = encoded_data

    # Inline CSS assets (backgrounds)
    for tag in soup.find_all("style"):
        if tag.string:
            tag.string = replace_asset_references(
                tag.string, r"url\(['\"]?(.*?)['\"]?\)"
            )

    # Inline JavaScript assets
    for tag in soup.find_all("script"):
        if tag.get("src"):
            src = tag["src"]
            if src.startswith(f"./{asset_dir}") or src.startswith(f"{asset_dir}"):
                file_path = os.path.join(asset_dir, os.path.basename(src))
                encoded_data = encode_file(file_path)
                if encoded_data:
                    new_tag = soup.new_tag("script")
                    new_tag.string = encoded_data
                    tag.replace_with(new_tag)
        elif tag.string:
            tag.string = replace_asset_references(
                tag.string,
                r"['\"](./{0}/.*?|{0}/.*?)['\"]".format(re.escape(asset_dir)),
            )

    return str(soup)


@app.command()
def generate(
    model: Annotated[str, Option()],
    messages: Annotated[Optional[Path], Option()] = "./messages.json",
    asset_folder: Annotated[Optional[Path], Option()] = "assets",
    temperature: Annotated[Optional[float], Option()] = 1.0,
    s3_bucket_name: Annotated[Optional[str], Option()] = "meeya-prompting-experiments",
):
    """
    Generate an ad using the model and prompts.
    """

    with open(messages.absolute(), "r") as f:
        messages = json.load(f)

    print("Requesting response from the model...")
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
    )

    response_raw = response.choices[0].message.content
    print(response_raw)

    pattern = r"```html(.*?)```"
    matches = re.findall(pattern, response_raw, re.DOTALL)

    if not matches:
        raise ValueError("No HTML content found in the response.")

    if len(matches) > 1:
        raise ValueError("Multiple HTML contents found in the response.")

    html_content = matches[0].strip()
    if not os.path.exists(asset_folder.absolute()):
        raise FileNotFoundError(f"Assets folder not found: {asset_folder}")

    rewritten_assets = inline_assets(html_content, str(asset_folder))
    print("Rewritten HTML:\n")
    print(rewritten_assets)

    metadata = {
        "model": model,
        "temperature": temperature,
        "messages": messages,
    }

    # Save locally to ./history/ads/{timestamp}
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    # write ./history/ads/{timestamp}/metadata.json, ./history/ads/{timestamp}/{model}/ad.html
    Path(f"./history/ads/{model}/{timestamp}").mkdir(parents=True, exist_ok=True)

    with open(f"./history/ads/{model}/{timestamp}/metadata.json", "w") as f:
        json.dump(metadata, f)

    with open(f"./history/ads/{model}/{timestamp}/ad.html", "w") as f:
        f.write(rewritten_assets)

    print("\nSave to S3? (y/n): ")
    save_to_s3 = input()

    # Upload both the messages and the HTML code to S3 if user types y
    # if user types y, sync folder to s3
    if save_to_s3 == "y":
        computer_name = get_computer_name()
        path_base = f"ads/{model}/{computer_name}/{timestamp}"
        s3.upload_file(
            f"./history/{path_base}/metadata.json",
            s3_bucket_name,
            f"{path_base}/metadata.json",
        )
        s3.upload_file(
            f"./history/",
            s3_bucket_name,
            f"ads/{model}/{computer_name}/{timestamp}/ad.html",
        )
        print(f"Uploaded to S3 at s3://{s3_bucket_name}/ads/{model}/{timestamp}")

    # Open the ad in the browser
    print("\nOpen in browser? (y/n): ")
    open_in_browser = input()
    if open_in_browser == "y":
        import webbrowser

        webbrowser.open(f"./history/ads/{model}/{timestamp}/{model}/ad.html")


if __name__ == "__main__":
    app()
