
USE gcc_chatbot;

-- ==========================================
-- 1. INSERT SAMPLE SECTORS
-- ==========================================

INSERT IGNORE INTO sectors
(sector_code, sector_name, description)
VALUES
('GARBAGE', 'Garbage Management',
 'Garbage collection and waste disposal issues'),

('ROAD', 'Road and Footpath',
 'Road damage, potholes and footpath issues'),

('STREETLIGHT', 'Street Light',
 'Street lighting and electrical maintenance issues'),

('WATER', 'Water Supply',
 'Water supply interruptions and related issues'),

('HEALTH', 'Public Health',
 'Public health and sanitation issues'),

('PARK', 'Parks',
 'Public parks and maintenance issues'),

('STORMWATER', 'Storm Water Drain',
 'Storm water drainage and flooding issues'),

('TOILET', 'Public Toilets',
 'Public toilet maintenance and sanitation issues');


-- ==========================================
-- 2. INSERT SAMPLE DEPARTMENTS
-- ==========================================

INSERT IGNORE INTO departments
(department_name, sector_id)

SELECT d.department_name, s.sector_id

FROM (
    SELECT 'Solid Waste Management' AS department_name,
           'GARBAGE' AS sector_code

    UNION ALL
    SELECT 'Roads and Infrastructure', 'ROAD'

    UNION ALL
    SELECT 'Electrical Maintenance', 'STREETLIGHT'

    UNION ALL
    SELECT 'Water Supply Maintenance', 'WATER'

    UNION ALL
    SELECT 'Public Health Maintenance', 'HEALTH'

    UNION ALL
    SELECT 'Parks Maintenance', 'PARK'

    UNION ALL
    SELECT 'Storm Water Drainage', 'STORMWATER'

    UNION ALL
    SELECT 'Public Toilet Maintenance', 'TOILET'
) AS d

JOIN sectors s
ON s.sector_code = d.sector_code;


-- ==========================================
-- 3. VERIFY INSERTED RECORDS
-- ==========================================

SELECT * FROM sectors;

SELECT
    d.department_id,
    d.department_name,
    s.sector_name
FROM departments d
JOIN sectors s
ON d.sector_id = s.sector_id;
