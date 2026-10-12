# Manual test guide: tenant-configurable CRM

## Where to test

The implementation is local, not deployed. Test an updated local or staging instance first, using disposable tenants and records. Your current production website will not show these changes until its frontend and backend are deployed.

For a MySQL deployment, take a database backup and apply `backend/migrations/20261006_business_neutral_fields.sql` before starting the updated backend. It adds custom-value storage to Customers and Tasks; it does not rewrite existing tenant settings or records. Deploy the frontend and backend together, then hard-refresh the browser. Do not replace the production database with a test database.

No more automated tests or builds were run after your request to stop testing. The latest additions need your manual verification and the normal release build.

## 1. Start from scratch

1. Sign up for a new company, Tenant A. Signup should ask only for company and administrator details, not industry.
2. Open Dashboard. Expect **Customize your CRM**, with an option to skip setup and use the basic CRM.
3. Add a lead. Expect Name, Phone, Email, Source, Owner and Follow-up Date. New leads start in New; pipeline stage is editable afterward.
4. Expect no Course, Internship or Client Project fields or forms. The basic dashboard must not show education category breakdowns.

## 2. Create your own dropdown and form

1. As Tenant A's administrator, open **Settings → Fields and Forms → Leads**.
2. Add a dropdown named **Service interest**. Add **Website** and **Design** choices. These are test examples, not system defaults.
3. Enable **Table column**, **Allow filtering**, and **Show in details**. Optionally enable **Use for dashboard category breakdown** on this dropdown.
4. Add a long-text field named **Website requirements**. Set its section to **Requirements**, mark it Required and open Advanced conditional visibility.
5. Configure: show when Service interest equals Website. Publish the form.
6. Add a lead with Design: Website requirements should be hidden and should not prevent saving.
7. Add a lead with Website: Website requirements should appear. Leaving it empty should prevent saving; filling it should allow saving.
8. Change a Design lead to Website: required requirements must be requested before saving.
9. Try setting two fields to depend on each other: publishing must reject the circular rule.

Repeat with number, currency, date, date-time, multiple choices, checkbox, short text and long text. Check defaults, ordering, help text, sections and visibility settings.

## 3. Preserve historical selections

1. Save a lead with Website selected.
2. Rename Website to Web development, then publish. The saved lead should show the new label without losing its selection.
3. Disable that option. Existing leads must still show it; new leads must not be able to choose it.
4. Disable the entire field. It must disappear from creation forms but remain readable on historical detail views when Show in details is enabled.
5. Re-enable the field. Its old values should still be present.

## 4. Verify tenant isolation and permissions

1. Create a second company, Tenant B, in a separate browser profile or private window.
2. Tenant B should start with basic fields, not Tenant A's Service interest or Website requirements.
3. Create a different dropdown for Tenant B. Return to Tenant A: Tenant B's field and choices must not appear.
4. Sign in as staff. Staff must not be able to publish field definitions, but should be able to edit values on records they are already permitted to edit.
5. Confirm staff cannot open another employee's or another tenant's restricted records.

## 5. Check every record surface

- **Lead table:** enable Table column; expect the field label and readable choice names, not `cf_` or `opt_` identifiers.
- **Search:** search for a saved custom text value or dropdown label. Matching records should appear.
- **More filters:** filter by Service interest; expect only matching records.
- **Details and Kanban:** expect readable saved custom values. Kanban shows up to three custom details to keep cards compact.
- **Customers:** configure Customer fields, then convert a lead to Won. Supply any required customer fields. Edit them in the customer detail view and save.
- **Tasks:** configure Task fields, create and edit a task, check defaults, table columns and filters.
- **Dashboard and Reports:** expect generic sales metrics without configured categories. After selecting a lead dropdown for category reporting, expect its actual option labels and counts.

## 6. Import and export

1. In Leads, choose **Import CSV** and select a form.
2. Download its template. Keep the stable field identifiers as the CSV header; enter normal values in the rows. Dropdowns accept active option names or identifiers. Separate multiple choices with `|`.
3. Import two valid records. They should appear in New; no external messages should be sent by importing.
4. Confirm that only Name and Phone Number are required for CSV import. Other form fields are optional in CSV files even when manual entry requires them. Try an unknown field, disabled dropdown choice, missing name or missing phone. Expect an error identifying the row, with no partial import.
5. Import a row with Notes and confirm its hot/warm/cold category is classified from the notes. Import a row without Notes and confirm it defaults to Warm.
6. Export leads or customers with custom columns enabled. Expect readable dropdown labels and historical selections, not raw option identifiers.

Current CSV import supports Leads only and does not enforce a CRM-level row or file-size limit. Deployment infrastructure may still enforce request-size and timeout limits. Dedicated Customer/Task CSV import screens are not included.

## 7. Workflows, chatbot and campaigns

- Create a status-change workflow with a custom-field condition and an **Update a custom field** action. Trigger it on a disposable lead; check the saved value and workflow run log. Disabled or unknown fields/options should be rejected.
- Ask the chatbot: `Show leads where Service interest is Website`. It should use your tenant's configured field and choices.
- Ask it to create a lead with a required custom value omitted: it should request clarification, not invent a value.
- Ask it to update a lead's Service interest to a valid configured choice. Review and confirm the proposed action; verify the record afterward.
- Try an invented or disabled choice. It must not be stored.
- In Campaigns, choose Custom Filters; check the tenant-defined audience filters. In the template preparation step, check custom-field value mapping. Use preview/draft mode only unless you intend to contact real recipients.
- For external integrations, send a disposable payload containing a valid `custom_fields` object. Confirm tenant scoping, validation and a generic form/category for a neutral tenant. Integration field mapping uses stable identifiers; arbitrary third-party column names are not automatically mapped.

## 8. Existing tenants and screen sizes

1. Open an existing education tenant. Its original forms, options and records should remain unchanged unless an administrator edits its own configuration.
2. Repeat lead, customer and task entry at desktop width and at mobile widths of 390px and 360px.
3. Check long labels, long option names, required-field errors, multiple selections, form-builder buttons and modal scrolling.
4. Tables may scroll inside their containers; the entire page should not scroll horizontally or clip form controls.

Record any problem with the page, tenant type, action, expected result, actual result and screenshot. Do not use customer-sensitive data in screenshots.
