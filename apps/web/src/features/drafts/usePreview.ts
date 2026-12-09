import { useQuery } from "@tanstack/react-query";
import { draftsApi } from "./api";

export const usePreview = (cid: string, enabled: boolean) => useQuery({ queryKey: ["draft-preview", cid], queryFn: () => draftsApi.preview(cid), enabled });
