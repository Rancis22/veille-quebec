module.exports = async function handler(req, res) {
  const url = 'https://supabase.co';
  const key = 'sb_publishable_YBc1RNL6gsMvFZwNbeaSMA_Zpt8KYsQ';

  try {
    const response = await fetch(url, {
      headers: {
        'apikey': key,
        'Authorization': `Bearer ${key}`
      }
    });
    const text = await response.text();
    if (!response.ok) {
      return res.status(response.status).json({ error: text });
    }
    res.setHeader('Content-Type', 'application/json');
    return res.status(200).send(text);
  } catch (error) {
    return res.status(500).json({ error: error.message });
  }
};
