export default async function handler(req, res) {
  const url = 'https://supabase.co';
  const key = 'sb_publishable_YBc1RNL6gsMvFZwNbeaSMA_Zpt8KYsQ';

  try {
    const response = await fetch(url, {
      headers: {
        'apikey': key,
        'Authorization': `Bearer ${key}`
      }
    });
    const data = await response.json();
    res.status(200).json(data);
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
}
