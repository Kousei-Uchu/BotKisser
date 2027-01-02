import { Article } from "@/components/wiki-article"

export default async function WikiPage({ params }: { params: Promise<{ slug: string[] }> }) {
  return <Article parts={(await params).slug} />
}
