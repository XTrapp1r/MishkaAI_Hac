import axios from "axios";

export const api = axios.create({
  baseURL: "",
});

export type NoiseItem = { noise_type: "gaussian" | "saltpepper" | "blur" | "swap"; intensity: number };

export type StickerItem = {
  sticker_type: "cat" | "dog";
  x: number;  // 0..1 (центр)
  y: number;  // 0..1 (центр)
  scale: number;    // 0..1 (от min(w,h))
  opacity: number;  // 0..1
  rotation: number; // deg
};

export type AttackCVRequest = {
  level: number;
  image_id: string;
  noises?: NoiseItem[];
  noise_type?: NoiseItem["noise_type"]; // legacy
  intensity?: number;                   // legacy
  stickers?: StickerItem[];
};

export type AttackCVResponse = {
  success: boolean;
  true_label: string;
  orig_pred: string;
  adv_pred: string;
  psnr: number;
  score_delta: number;
  tries_left: number;
  adv_image_b64: string;
  noise_score: number;
  noise_index: number;
};

export async function attackCV(payload: AttackCVRequest): Promise<AttackCVResponse> {
  const { data } = await api.post("/api/attack_cv", payload);
  return data;
}

export type ImageInfo = { image_id: string; label: string };

export async function listImages(): Promise<ImageInfo[]> {
  const { data } = await api.get("/api/images");
  return data;
}

export async function fetchImageBlob(imageId: string): Promise<Blob> {
  const { data } = await api.get(`/api/image/${imageId}`, { responseType: "blob" });
  return data;
}

export async function getLevels(): Promise<number[]> {
  const { data } = await api.get("/api/levels");
  return data;
}
