/** 音频封面/头像：Electron 选图、上传/移除与图片 URL 解析。 */
import { ref } from 'vue'
import {
  removeAudioAlbumCover,
  removeAudioArtistImage,
  setAudioAlbumCover,
  setAudioArtistImage,
} from '@/infrastructure/http/audioOrganization'
import { resolveLibraryMediaUrl, withMediaCacheBust } from '@/infrastructure/http/mediaUrl'
import {
  audioErrorMessage,
  type AudioAlbumDetail,
  type AudioArtistDetail,
} from '@/domain/audioOrganization'

const AUDIO_IMAGE_FILTER = { name: 'Image', extensions: ['jpg', 'jpeg', 'png', 'webp'] }

export function audioImageSrc(url?: string | null, version?: string | null): string {
  return withMediaCacheBust(resolveLibraryMediaUrl(url), version)
}

export function useAudioImageAssets() {
  const busy = ref(false)
  const error = ref('')

  async function pickPath(): Promise<string | null> {
    const paths = (await window.electron?.selectFiles?.([AUDIO_IMAGE_FILTER])) ?? []
    return paths[0] ?? null
  }

  async function run<T>(action: () => Promise<T>): Promise<T | null> {
    if (busy.value) return null
    busy.value = true
    error.value = ''
    try {
      return await action()
    } catch (cause) {
      error.value = audioErrorMessage(cause)
      return null
    } finally {
      busy.value = false
    }
  }

  async function chooseAlbumCover(albumId: number): Promise<AudioAlbumDetail | null> {
    const path = await pickPath()
    if (!path) return null
    return run(() => setAudioAlbumCover(albumId, path))
  }

  async function removeAlbumCover(albumId: number): Promise<AudioAlbumDetail | null> {
    return run(() => removeAudioAlbumCover(albumId))
  }

  async function chooseArtistImage(artistId: number): Promise<AudioArtistDetail | null> {
    const path = await pickPath()
    if (!path) return null
    return run(() => setAudioArtistImage(artistId, path))
  }

  async function removeArtistImage(artistId: number): Promise<AudioArtistDetail | null> {
    return run(() => removeAudioArtistImage(artistId))
  }

  return {
    busy,
    error,
    chooseAlbumCover,
    removeAlbumCover,
    chooseArtistImage,
    removeArtistImage,
  }
}
