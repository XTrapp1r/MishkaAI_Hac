import api from './client';

export type NoiseItem = {
  noise_type: 'gaussian' | 'saltpepper' | 'blur' | 'swap';
  intensity: number; // 0..1
};

export type AttackCVRequest = {
  level: number;
  image_id: string;
  noises: NoiseItem[];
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
  noise_score: number;   // ✅ 0..100 (чем ниже — тем «грязнее» картинка)
  noise_index: number;   // ✅ 0..1  (нормированный индекс)
};

export type ImageInfo = {
  image_id: string;
  label: 'cats' | 'dogs' | string;
};

function encodeImageId(imageId: string) {
  return imageId.split('/').map(encodeURIComponent).join('/');
}

export async function getLevels(): Promise<number[]> {
  const { data } = await api.get('/api/levels');
  return data;
}

export async function listImages(label?: 'cats' | 'dogs'): Promise<ImageInfo[]> {
  const { data } = await api.get('/api/images', { params: label ? { label } : {} });
  return data;
}

export async function fetchImageBlob(imageId: string): Promise<Blob> {
  const url = `/api/image/${encodeImageId(imageId)}`;
  const { data } = await api.get(url, { responseType: 'blob' });
  return data as Blob;
}

export async function attackCV(payload: AttackCVRequest): Promise<AttackCVResponse> {
  const { data } = await api.post('/api/attack_cv', payload);
  return data;
}
