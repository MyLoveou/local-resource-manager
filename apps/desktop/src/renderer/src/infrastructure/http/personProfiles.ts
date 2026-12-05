import client from './client'

export interface PersonProfile {
  personId: number
  bio: string
  avatarUrl: string
  links: string[]
  updatedAt?: string | null
}

export interface PersonProfileInput {
  bio: string
  avatar_url: string
  links: string[]
}

export async function getPersonProfile(personId: number): Promise<PersonProfile> {
  const { data } = await client.get<PersonProfile>(`/library/persons/${personId}/profile`)
  return data
}

export async function savePersonProfile(
  personId: number,
  input: PersonProfileInput,
): Promise<PersonProfile> {
  const { data } = await client.put<PersonProfile>(`/library/persons/${personId}/profile`, input)
  return data
}
