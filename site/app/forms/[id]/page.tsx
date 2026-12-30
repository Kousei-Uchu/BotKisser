import { DenForms } from "@/components/den-forms"

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  return <DenForms key={id} formId={id} />
}
