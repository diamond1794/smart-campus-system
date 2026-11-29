# Database import guide

The schema and fictional sample fixtures are in [`smart_campus_db.sql`](smart_campus_db.sql).

## Before import

1. Start MySQL from the XAMPP Control Panel and open phpMyAdmin locally.
2. If `smart_campus_db` already exists, export a backup first. Review its tables and data before importing. The SQL uses `CREATE ... IF NOT EXISTS` and contains no `DROP` or `TRUNCATE`; however, it does not alter an existing same-named table whose columns differ.
3. Check that the reserved sample ID range beginning at `900000001` is not already used in the related tables. Those IDs are reserved for the clearly labeled fixtures. The sample `@example.org` accounts use unusable password placeholders.

## Import

1. In phpMyAdmin, choose **Import** from the top menu.
2. Select `smart_campus_db.sql` and keep the format set to **SQL**.
3. Click **Import**. The script creates the database if needed, selects it, creates missing tables, seeds the five role codes, and adds fictional sample rows.
4. Open the `smart_campus_db` database and confirm the tables and relations. Use the read-only example queries at the end of the SQL file to inspect the sample records.

If the same-named database has a different schema, do not assume this create-if-missing script upgrades it. Back up first, compare the current schema with the script, and prepare a versioned migration for the differences.

## Export

Select `smart_campus_db` in phpMyAdmin, choose **Export**, use **Custom** if you need to include triggers/routines or adjust options, select SQL format, and download the export. Store backups securely because the database may later contain private student information.
