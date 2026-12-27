import fs from "fs/promises";
import path from "path";

export async function GET() {
  const html = await fs.readFile(
    path.join(process.cwd(), "app/level-calculator/index.html"),
    "utf8"
  );

  return new Response(html, {
    headers: {
      "Content-Type": "text/html; charset=utf-8",
    },
  });
}