-- Tells Supabase which login belongs to whom. Make the four logins first (Authentication > Users > Add user).
-- Paste this into the SQL Editor, change the four emails there, and press Run. Don't save real emails in this file.
-- The names must be spelled exactly as in people.json on the Pi.

select baxi_private.person('akshay@example.com', 'Akshay') as result
union all select baxi_private.person('afreen@example.com', 'Afreen')
union all select baxi_private.person('abhishek@example.com', 'Abhishek')
union all select baxi_private.robot('robot@example.com');
