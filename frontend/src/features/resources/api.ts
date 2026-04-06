import { api } from "@/lib/api";
import type { ResourceStatus } from "@/types";

export type ResourceDto = {
  id: string;
  name: string;
  status: ResourceStatus;
  modality: string;
};

type Envelope<T> = { success: boolean; data: T };

export async function fetchResources(topicId: string): Promise<ResourceDto[]> {
  const { data } = await api.get<Envelope<ResourceDto[]>>(`/topics/${topicId}/resources`);
  return data.data;
}

export async function uploadResource(topicId: string, file: File, name: string): Promise<{ id: string }> {
  const form = new FormData();
  form.append("file", file);
  form.append("name", name);
  const { data } = await api.post<Envelope<{ id: string }>>(`/topics/${topicId}/resources`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data.data;
}

export async function deleteResource(topicId: string, resourceId: string): Promise<void> {
  await api.delete(`/topics/${topicId}/resources/${resourceId}`);
}
