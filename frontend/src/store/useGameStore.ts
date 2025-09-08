import { create } from 'zustand';
import type { AttackCVResponse } from '@/api/attack';
import type { NoiseItem } from '@/api/attack';

type State = {
  level: number;
  noises: NoiseItem[];     // ✅ список шумов
  imageId?: string;
  loading: boolean;
  lastResult?: AttackCVResponse;
};

type Actions = {
  setLevel: (v: number) => void;
  setNoises: (items: NoiseItem[]) => void;
  setImageId: (id?: string) => void;
  setLoading: (v: boolean) => void;
  setResult: (r?: AttackCVResponse) => void;
  reset: () => void;
};

export const useGameStore = create<State & Actions>((set) => ({
  level: 1,
  noises: [{ noise_type: 'gaussian', intensity: 0.25 }], // дефолт
  imageId: undefined,
  loading: false,
  lastResult: undefined,
  setLevel: (v) => set({ level: v }),
  setNoises: (items) => set({ noises: items }),
  setImageId: (id) => set({ imageId: id }),
  setLoading: (v) => set({ loading: v }),
  setResult: (r) => set({ lastResult: r }),
  reset: () => set({ lastResult: undefined, noises: [{ noise_type: 'gaussian', intensity: 0.25 }] })
}));
