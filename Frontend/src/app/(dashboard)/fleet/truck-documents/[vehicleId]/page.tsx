import { VehicleDocumentsWorkspace } from "../vehicle-documents-workspace";

export default async function TruckDocumentDetailPage({
  params,
}: {
  params: Promise<{ vehicleId: string }>;
}) {
  const { vehicleId } = await params;
  return <VehicleDocumentsWorkspace key={vehicleId} vehicleId={vehicleId} />;
}
