// The place/investigation a Blind Spot Explorer, Many Ways of Knowing and Question Lab route works on: the opaque investigation id in the path
// (read server-side under the usual authorisation), or, for a guest, the in-memory place selection.
// Nothing is created by arriving here.
import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { investigationsApi } from "../../features/investigations/api";
import { usePlaceSelection } from "../map/placeSelection";

export function useScreenContext() {
  const { id } = useParams<{ id: string }>();
  const selection = usePlaceSelection();
  const inv = useQuery({ queryKey: ["investigation", id], queryFn: () => investigationsApi.get(id!), enabled: !!id });
  const qs = useQuery({ queryKey: ["investigation-questions", id], queryFn: () => investigationsApi.questions(id!), enabled: !!id });
  const latestQuestion = qs.data?.original.at(-1) ?? null;
  return {
    investigationId: id, inv: inv.data, isLoading: !!id && inv.isLoading, error: id ? inv.error : null,
    label: id ? (inv.data?.title ?? "Investigation") : selection?.label ?? null,
    aoiGeojson: inv.data?.aoi?.geometry_geojson ?? null, hasAoi: id ? !!inv.data?.aoi : !!selection,
    selection: id ? null : selection, latestQuestion,
    back: id ? { to: `/investigations/${id}`, label: "Back to the investigation" } : { to: selection ? "/explore/place" : "/map", label: selection ? "Back to the place" : "Back to the map" },
  };
}
