"""Offline smoke tests for generated Daily Scope content assets."""
import importlib.util
import json
import tempfile
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        controller_path = temp / "controller_results.json"
        design_path = temp / "design_results.json"
        posts = temp / "generated_posts"
        designs_out = temp / "design_out.json"
        content_out = temp / "content_out.json"

        product = {
            "id": "DS-TEST",
            "status": "verified",
            "verification": {
                "product_url": "https://www.trendyol.com/example-product",
                "product_name": "Test Ürün Başlığı",
                "variant": "Model 256 GB",
                "seller": "Test Satıcı",
                "price_try": 1299.90,
                "currency": "TRY",
                "availability": "in_stock",
                "checked_at_utc": "2026-12-08T12:00:00+00:00"
            }
        }
        controller_path.write_text(json.dumps({"tasks": [product]}, ensure_ascii=False), encoding="utf-8")

        designer = load_module("daily_scope_designer", SCRIPTS / "designer.py")
        designer.CTRL, designer.OUT, designer.POSTS = controller_path, designs_out, posts
        designer.main()
        design_data = json.loads(designs_out.read_text(encoding="utf-8"))
        assert design_data["design_count"] == 1, "Designer did not create one design"
        png_path = posts / "DS-TEST.png"
        assert png_path.exists(), "PNG file was not created"
        with Image.open(png_path) as image:
            assert image.format == "PNG", "Output is not PNG"
            assert image.size == (1080, 1350), f"Unexpected dimensions: {image.size}"

        content = load_module("daily_scope_content", SCRIPTS / "content.py")
        content.CTRL, content.DESIGN, content.OUT = controller_path, designs_out, content_out
        content.main()
        content_data = json.loads(content_out.read_text(encoding="utf-8"))
        assert content_data["draft_count"] == 1, "Content manager did not create one draft"
        caption = content_data["drafts"][0]["caption"]
        assert "Varyant:" in caption, "Caption variant label missing"
        assert "\n" in caption, "Caption lines are not separated"
        assert content_data["drafts"][0]["image_file_png"].endswith(".png"), "PNG reference missing"

        invalid = dict(product)
        invalid["id"] = "DS-BAD"
        invalid["verification"] = dict(product["verification"], product_url="https://example.com/product")
        controller_path.write_text(json.dumps({"tasks": [invalid]}, ensure_ascii=False), encoding="utf-8")
        content.OUT = temp / "invalid_content.json"
        content.main()
        invalid_data = json.loads(content.OUT.read_text(encoding="utf-8"))
        assert invalid_data["draft_count"] == 0, "External product URL should be rejected"

    print("Daily Scope smoke tests passed: PNG 1080x1350, caption formatting, URL validation.")

if __name__ == "__main__":
    main()
