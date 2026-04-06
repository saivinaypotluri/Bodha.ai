import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { topicKeys } from "@/constants/queryKeys";
import { deleteResource, fetchResources, uploadResource } from "@/features/resources/api";
import { useAuthStore } from "@/stores/authStore";
import type { ResourceStatus } from "@/types";

function statusLabel(s: ResourceStatus) {
  switch (s) {
    case "processing":
      return "Processing";
    case "ready":
      return "Ready";
    case "failed":
      return "Failed";
    default:
      return "Pending";
  }
}

export function ResourcePanel({ topicId }: { topicId: string }) {
  const qc = useQueryClient();
  const role = useAuthStore((s) => s.user?.role);
  const { data, isLoading } = useQuery({
    queryKey: topicKeys.resources(topicId),
    queryFn: () => fetchResources(topicId),
    refetchInterval: (q) => {
      const list = q.state.data;
      if (!list) return false;
      return list.some((r) => r.status === "processing" || r.status === "pending") ? 3000 : false;
    },
  });

  const uploadMut = useMutation({
    mutationFn: ({ file, name }: { file: File; name: string }) => uploadResource(topicId, file, name),
    onSuccess: () => qc.invalidateQueries({ queryKey: topicKeys.resources(topicId) }),
  });

  const deleteMut = useMutation({
    mutationFn: (resourceId: string) => deleteResource(topicId, resourceId),
    onSuccess: () => qc.invalidateQueries({ queryKey: topicKeys.resources(topicId) }),
  });

  const onDrop = useCallback(
    (accepted: File[]) => {
      const file = accepted[0];
      if (file) {
        uploadMut.mutate({ file, name: file.name });
      }
    },
    [uploadMut]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    multiple: false,
    disabled: role !== "admin",
  });

  const processing = data?.some((r) => r.status === "processing" || r.status === "pending");

  return (
    <div className="flex flex-col gap-4">
      <h2 className="font-display text-2xl">Resources</h2>
      {processing && (
        <p className="rounded-sketch border border-ink bg-accent-yellow/30 px-2 py-1 font-body text-sm" role="status">
          Ingestion in progress — modes may be limited.
        </p>
      )}
      {role === "admin" && (
        <div
          {...getRootProps()}
          className={`sketch-box cursor-pointer bg-white p-4 text-center font-body text-sm ${
            isDragActive ? "bg-accent-sky/20" : ""
          }`}
        >
          <input {...getInputProps()} />
          Drop a file or click to upload
        </div>
      )}
      {isLoading && <p className="font-body">Loading…</p>}
      <ul className="flex flex-col gap-2">
        {data?.map((r) => (
          <li key={r.id} className="sketch-box flex items-center justify-between bg-paper px-2 py-2">
            <span className="truncate font-body text-sm">{r.name}</span>
            <span className="text-xs">{statusLabel(r.status)}</span>
            {role === "admin" && (
              <button
                type="button"
                aria-label={`Delete ${r.name}`}
                className="text-accent-coral"
                onClick={() => deleteMut.mutate(r.id)}
              >
                ×
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
