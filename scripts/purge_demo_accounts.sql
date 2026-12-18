-- =============================================================================
-- LabLine Database Credential Reset SQL
-- Wipes all existing user credentials & activity logs cleanly while preserving
-- historical booking/clinical records. After running this, restart the backend
-- (or run scripts/purge_demo_accounts.py) to re-seed the 3 module accounts:
--   1. Patient / User:  arya16@gmail.com / 12345678
--   2. Technician:      yashasrao67@gmail.com / 12345678
--   3. Administrator:   nithinshetty1166@gmail.com / 12345678
-- =============================================================================

-- 1. Detach user foreign keys on bookings so medical/test records remain intact
UPDATE bookings
SET user_id = NULL
WHERE user_id IS NOT NULL;

-- 2. Wipe all existing user activity logs and user credentials
DELETE FROM user_activity;
DELETE FROM users;

-- 3. Update any legacy phlebotomist demo names
UPDATE phlebotomists
SET name = 'Vijay Nair'
WHERE name = 'Varshith Gowda';

-- 4. Verify users table is clean prior to backend startup seeding
SELECT COUNT(*) AS remaining_users FROM users;
