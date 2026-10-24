import {
  IconArrowLeft,
  IconArrowRight,
  IconBook2,
  IconBriefcase,
  IconBulb,
  IconCalendarCheck,
  IconChartBar,
  IconChevronRight,
  IconHelpCircle,
  IconLifebuoy,
  IconMessageCircle,
  IconRocket,
  IconRobot,
  IconSearch,
  IconSettings,
  IconShieldCheck,
  IconTargetArrow,
  IconUsers,
} from "@tabler/icons-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const SECTIONS = [
  {
    id: "getting-started",
    title: "Settings and setup",
    summary: "Finish the company, integrations, forms, team access and safety settings before daily CRM work begins.",
    articles: [
      {
        title: "Tenant administrator: complete first-time setup",
        text: "Start here when your company first receives a DigiDARA CRM workspace. Complete these stages in order before inviting staff or sending customer messages.",
        guideSections: [
          {
            title: "1. Complete the Company Profile",
            summary: "Add the correct company identity before employees begin using the CRM.",
            steps: ["Prepare the official company name, logo, business email, phone number, website, city and GST number when applicable.", "Open Settings > Company & Integrations and complete the Company Profile section.", "Save the profile and confirm the company name and logo appear correctly in the workspace.", "Copy the workspace code and store it securely; employees need it when signing in."],
            action: ["Read the Company Profile guide", "/help-center?section=getting-started&article=1"],
          },
          {
            title: "2. Connect WhatsApp Business",
            summary: "Create or prepare the Meta business assets needed for CRM messaging.",
            steps: ["Create a Meta Business Portfolio and a Meta developer app for your company.", "Add the WhatsApp product, create or select a WhatsApp Business Account and verify a business phone number.", "Create a system user access token with the required WhatsApp permissions.", "Enter the four values requested by the CRM and save the integration.", "Send a controlled test before creating templates or campaigns."],
            action: ["Read the WhatsApp setup guide", "/help-center?section=getting-started&article=2"],
          },
          {
            title: "3. Connect the company Gmail account",
            summary: "Create a dedicated sending connection for email and fallback login codes.",
            steps: ["Choose the company Gmail or Google Workspace mailbox that the CRM may send from.", "Turn on Google 2-Step Verification for that account.", "Create a 16-character Google app password for DigiDARA CRM.", "Enter the Gmail address and app password in Settings, then save and test."],
            action: ["Read the Gmail setup guide", "/help-center?section=getting-started&article=3"],
          },
          {
            title: "4. Add branches and departments",
            summary: "Create the organization choices used when employees are added and work is assigned.",
            steps: ["List every office, location or remote-work group your company needs.", "List the departments that describe how employees are organized, such as Sales, Support or Accounts.", "Open Settings > Branches & Departments and add the choices one at a time.", "Check spelling before adding employees because these names appear in employee forms and team organization.", "Keep at least one branch and one department, then assign the correct choices when creating each employee."],
            action: ["Read the Branches & Departments guide", "/help-center?section=getting-started&article=4"],
          },
          {
            title: "5. Customize fields and forms",
            summary: "Make lead forms, table columns, sources and pipeline stages match the company's real process.",
            steps: ["Write down the information staff must collect from every lead before changing the CRM.", "Open Settings > Fields and Forms and review the existing form before creating a new one.", "Add only useful custom fields, choose the correct field type and configure dropdown choices where required.", "Review table columns, lead sources and pipeline stages so staff use consistent choices.", "Preview the form, then select Publish Lead Forms or Publish changes to make the configuration live."],
            action: ["Read the Fields & Forms guide", "/help-center?section=getting-started&article=5"],
          },
          {
            title: "6. Configure AI Follow-ups",
            summary: "Set safe timing, message limits and delivery rules before automatic outreach begins.",
            steps: ["Connect the WhatsApp or Gmail channel the company will use.", "Open Settings > AI Follow-ups and leave automation paused while configuring it.", "Choose how many days Hot, Warm and Cold leads should wait between messages.", "Set the company's operating hours and working days.", "Set maximum follow-ups and a no-response stopping limit.", "Choose the delivery channel, save the policy and test with one non-sensitive lead before enabling automation."],
            action: ["Read the complete AI Follow-ups guide", "/help-center?section=getting-started&article=6"],
          },
          {
            title: "7. Create roles and permissions",
            summary: "Give each employee only the pages and actions required for their job.",
            steps: ["List the responsibilities for each job before creating roles.", "Open Employees > Roles and create a clearly named role from the closest template.", "Enable only the necessary page and action permissions, then save the role.", "Open Settings > Permissions to review the completed role access.", "Assign the role to one test employee and verify the account before assigning it to the wider team."],
            action: ["Read the complete Roles & Permissions guide", "/help-center?section=getting-started&article=7"],
          },
        ],
        note: "DigiDARA CRM is permission-based. A missing page normally means that your role or plan does not include it; it does not mean your company data has been deleted.",
      },
      {
        title: "Company Profile: complete setup guide",
        text: "Complete the company identity first. The saved profile controls the business name, contact information and branding that users see across the CRM.",
        guideSections: [
          {
            title: "1. Collect the correct company information",
            summary: "Use approved business information rather than temporary or personal details.",
            steps: ["Confirm the official company or trading name.", "Prepare the company email, phone number, website and city.", "Keep the GST number ready when it applies to your business.", "Prepare a clear PNG, JPEG or WebP logo that is no larger than 1 MB.", "Choose one administrator who is responsible for keeping these details current."],
          },
          {
            title: "2. Open Company & Integrations",
            summary: "The Company Profile is the first section of the Settings workspace.",
            steps: ["Sign in with an administrator account.", "Select Settings from the left navigation.", "Open the Company & Integrations tab.", "Locate Company Profile before the integration cards."],
            action: ["Open Company Profile", "/settings?tab=integrations"],
          },
          {
            title: "3. Enter the profile details",
            summary: "Complete every field that your company uses.",
            steps: ["Enter the company name exactly as staff should see it.", "Add the business tagline when available.", "Enter the website using the complete address, such as https://example.com.", "Enter the monitored business email and phone number.", "Add the city and GST number where applicable.", "Upload the approved logo and check that it is not cropped or blurry."],
          },
          {
            title: "4. Save and verify the profile",
            summary: "Do not leave the page until the CRM confirms the save.",
            steps: ["Select Save profile.", "Wait for the success notification.", "Refresh once and confirm every value remains correct.", "Check the sidebar and account area for the correct company name and logo.", "Correct any spelling or contact error immediately."],
          },
          {
            title: "5. Protect and share the workspace code",
            summary: "The workspace code helps employees enter the correct company workspace at login.",
            steps: ["Use Copy beside Workspace code.", "Share it only with approved employees through a secure company channel.", "Do not publish it on a website, social media page or public document.", "Employees still require their own active CRM account and credentials; the workspace code alone does not grant access."],
            note: "DigiDARA support will never ask for an employee password, one-time login code, Gmail app password or WhatsApp access token.",
          },
        ],
      },
      {
        title: "WhatsApp Business: Meta setup and CRM connection",
        text: "This guide explains the complete path from a new Meta business setup to a working WhatsApp connection inside DigiDARA CRM. Complete it with a company owner or authorized administrator.",
        guideSections: [
          {
            title: "1. Prepare the business and phone number",
            summary: "Collect the required information before opening Meta's setup screens.",
            steps: ["Use a real Facebook account belonging to the authorized person who will administer the business; do not create a fake shared profile.", "Prepare the legal business name, address, website, business email and registration documents because Meta may request verification.", "Choose a business phone number that can receive an SMS or voice verification call.", "A dedicated number that is not currently registered in WhatsApp is the simplest option.", "If the number is already used in WhatsApp or WhatsApp Business, follow the migration or coexistence option shown by Meta; do not remove the existing account until its chat and backup impact is understood."],
            note: "The phone number entered into Meta is different from the Phone Number ID copied into the CRM. The CRM requires Meta's numeric ID, not the visible phone number.",
          },
          {
            title: "2. Create a Meta Business Portfolio",
            summary: "The Business Portfolio owns the app, WhatsApp account and people who manage them.",
            steps: ["Open Meta Business Suite and sign in.", "Choose Create business portfolio when your company does not already have one.", "Enter the official business name, your name and a monitored company email.", "Confirm the verification email sent by Meta.", "Open Business Settings and confirm that you are listed as an administrator.", "Complete Business Info and start business verification when Meta makes it available or requires it."],
            action: ["Open Meta Business Suite", "https://business.facebook.com/"],
          },
          {
            title: "3. Create the Meta developer app",
            summary: "Create one business app specifically for the CRM WhatsApp connection.",
            steps: ["Open Meta for Developers and sign in with the same authorized Facebook account.", "Complete developer registration if Meta asks for it.", "Select My Apps, then Create App.", "Choose the WhatsApp use case when shown. If Meta instead asks for an app type, choose Other and then Business.", "Enter a clear app name such as Company Name CRM WhatsApp.", "Select the correct Business Portfolio and create the app.", "In App Settings > Basic, copy the App ID for later; do not copy the App Secret into the CRM."],
            action: ["Open Meta App Dashboard", "https://developers.facebook.com/apps/"],
          },
          {
            title: "4. Add WhatsApp and create the business account",
            summary: "Connect the app to the company's WhatsApp Business Account, also called a WABA.",
            steps: ["Inside the app, add or configure the WhatsApp product.", "Choose API Setup or Getting Started.", "Select the correct Business Portfolio.", "Create a new WhatsApp Business Account or select the company's existing account.", "Use Meta's temporary test number first when you want to confirm the setup without contacting real customers.", "Accept the WhatsApp Business terms when the authorized administrator has reviewed them."],
            action: ["Open the official WhatsApp developer hub", "https://whatsappbusiness.com/developers/developer-hub/"],
          },
          {
            title: "5. Add and verify the production phone number",
            summary: "The number becomes the sender customers see in WhatsApp.",
            steps: ["In WhatsApp > API Setup, select Add phone number.", "Enter the customer-facing business display name, category and description accurately.", "Enter the number with the correct country code.", "Choose SMS or voice call and enter the verification code received on that number.", "Set and securely store the six-digit two-step verification PIN when Meta requests it.", "Wait until WhatsApp Manager shows the number as connected before continuing."],
          },
          {
            title: "6. Copy the three Meta IDs",
            summary: "Copy each numeric value from the correct location and label it before leaving Meta.",
            steps: ["WhatsApp Business Account ID: copy the WABA ID shown in WhatsApp > API Setup or WhatsApp Manager.", "Meta App ID: copy the App ID from App Settings > Basic.", "Phone Number ID: select the verified number in WhatsApp > API Setup and copy Phone number ID.", "Keep the values in a temporary private note labelled WABA ID, App ID and Phone Number ID so they cannot be mixed up.", "Do not copy the Business Portfolio ID, visible phone number or App Secret into these CRM fields."],
          },
          {
            title: "7. Create the production system-user access token",
            summary: "Replace the temporary test token with a controlled business token.",
            steps: ["Open Meta Business Settings and select the correct Business Portfolio.", "Go to Users > System users and create an Admin system user named DigiDARA CRM.", "Assign the Meta app to this system user with the access Meta requires to manage the app.", "Assign the WhatsApp Business Account and its phone-number asset with full control needed for messaging and templates.", "Select Generate new token, choose the CRM WhatsApp app and choose the longest expiry Meta permits for your business.", "Enable whatsapp_business_management and whatsapp_business_messaging. Enable business_management only when Meta requires it for the selected business assets.", "Generate the token and copy it immediately because Meta may show it only once."],
            note: "Treat the access token like a password. Never place it in email, chat, screenshots or support tickets. If it is exposed, revoke it in Meta and create a replacement.",
            action: ["Open Meta Business Settings", "https://business.facebook.com/settings/"],
          },
          {
            title: "8. Enter the WhatsApp values in DigiDARA CRM",
            summary: "Save the four Meta values in the matching CRM fields.",
            steps: ["Open Settings > Company & Integrations.", "Find the WhatsApp Business card.", "Paste the WhatsApp Business Account ID into its matching field.", "Paste the Meta App ID into Meta App ID.", "Paste the Phone Number ID—not the visible phone number—into Meta phone number ID.", "Paste the system-user token into Access token.", "Select Save and wait until the WhatsApp status shows connected or configured."],
            action: ["Open WhatsApp Integration", "/settings?tab=integrations#whatsapp-integration"],
          },
          {
            title: "9. Test the connection safely",
            summary: "Prove the connection works before sending campaigns or enabling automation.",
            steps: ["Create or choose a test lead/customer with a phone number you control and the required WhatsApp consent.", "Send one approved test or utility message.", "Confirm that Meta accepts the message and that it arrives on the test phone.", "Check the CRM delivery status and message history.", "If inbound replies or delivery updates do not appear, contact DigiDARA support to verify the deployed webhook; there is no webhook secret field for a tenant to paste into this Settings card."],
          },
          {
            title: "10. Create approved templates before campaigns",
            summary: "Meta must approve templates used for business-initiated campaign messages.",
            steps: ["Open Settings > WhatsApp Templates.", "Choose a ready-made template or create one with a clear purpose and correct category.", "Add example values for every numbered variable.", "Submit the template to Meta and wait for Approved status.", "Send a test with the approved template before using it with a real audience.", "Record marketing consent and honor opt-outs before any promotional send."],
            action: ["Open WhatsApp Templates", "/settings?tab=whatsapp_templates"],
          },
          {
            title: "11. Fix common connection problems",
            summary: "Check the exact field and asset assignments before creating new credentials.",
            steps: ["Invalid token: confirm it is a system-user token for the same app and has not expired or been revoked.", "Phone number not found: confirm the Phone Number ID belongs to the selected WABA and is not the visible number.", "Templates do not load: confirm whatsapp_business_management permission and WABA asset access.", "Messages fail: confirm whatsapp_business_messaging permission, number status, customer consent and approved template status.", "App or WABA missing during token creation: assign both assets to the same system user in the correct Business Portfolio.", "Still blocked: capture the Meta error code and screen name, but hide all tokens and personal customer data before contacting support."],
          },
        ],
        note: "Meta changes dashboard labels and may require additional business verification. Use the equivalent Business Portfolio, WhatsApp, API Setup and System users screens when wording differs.",
      },
      {
        title: "Gmail: app password and CRM connection",
        text: "Connect a company-controlled Gmail or Google Workspace mailbox so DigiDARA CRM can send permitted email. Never use the mailbox's normal Google password in the CRM.",
        guideSections: [
          {
            title: "1. Choose the sending mailbox",
            summary: "Use a monitored company address that recipients will recognize.",
            steps: ["Choose a dedicated address such as sales@company.com or support@company.com.", "Confirm the company controls the account and its recovery email and phone.", "Sign in and send a normal email manually to confirm the mailbox works.", "For Google Workspace, ask the Workspace administrator whether app passwords are permitted for this user."],
          },
          {
            title: "2. Turn on Google 2-Step Verification",
            summary: "Google requires 2-Step Verification before most accounts can create an app password.",
            steps: ["Open the Google Account Security page while signed in to the sending mailbox.", "Under How you sign in to Google, select 2-Step Verification.", "Follow Google's prompts and add a secure second step.", "Add or confirm recovery information and store backup codes securely.", "Return to the Security page and confirm 2-Step Verification is On."],
            action: ["Open Google Account Security", "https://myaccount.google.com/security"],
          },
          {
            title: "3. Create an app password for DigiDARA CRM",
            summary: "An app password is a separate 16-character credential used only by the CRM connection.",
            steps: ["Open Google App Passwords and sign in again if requested.", "Enter a descriptive app name such as DigiDARA CRM.", "Select Create.", "Copy the generated 16-character app password immediately; Google normally shows it only once.", "Store it temporarily in a secure password manager until the CRM save is complete."],
            note: "If App Passwords is missing, the account may use security-key-only 2-Step Verification, Advanced Protection or an organization policy that blocks app passwords. Ask the Google Workspace administrator; do not turn off security controls to bypass the restriction.",
            action: ["Create a Google app password", "https://myaccount.google.com/apppasswords"],
          },
          {
            title: "4. Save Gmail in DigiDARA CRM",
            summary: "Enter only the mailbox address and generated app password.",
            steps: ["Open Settings > Company & Integrations.", "Find the Gmail card.", "Enter the complete Gmail or Google Workspace email address.", "Paste the generated app password into App password.", "Select Save and wait for the Gmail status to show configured.", "The CRM intentionally hides the saved password after configuration."],
            action: ["Open Gmail Integration", "/settings?tab=integrations#gmail-integration"],
          },
          {
            title: "5. Send a controlled test email",
            summary: "Verify the sender, delivery and reply path before staff use it.",
            steps: ["Use a test lead or customer with an email address you control.", "Send a short non-sensitive test message from the CRM.", "Confirm the message arrives and displays the expected From address.", "Reply to the email and confirm the company team knows which inbox receives replies.", "Check Spam when the first message does not appear in Inbox."],
          },
          {
            title: "6. Maintain and troubleshoot Gmail",
            summary: "Google may revoke an app password after security changes.",
            steps: ["Authentication failed: confirm the full Gmail address and use the app password, not the normal account password.", "Password stopped working after changing the Google password: create a new app password and replace it in CRM Settings.", "App Passwords unavailable: ask the Google Workspace administrator to review account policy.", "Email rejected or rate-limited: review the returned Gmail error, recipient address and Google sending limits before retrying.", "Employee leaves or access changes: revoke the old app password, create a replacement under an authorized company account and update the CRM."],
            action: ["Read Google's app-password help", "https://support.google.com/mail/answer/185833"],
          },
        ],
        note: "The Gmail integration belongs to the company workspace. Do not connect a personal employee mailbox that the company cannot recover or audit.",
      },
      {
        title: "Branches & Departments: complete setup guide",
        text: "Set up the company structure before adding employees. A branch identifies where an employee works, while a department identifies the team or business function they belong to.",
        guideSections: [
          {
            title: "1. Understand the difference",
            summary: "Use branches for locations and departments for teams.",
            steps: ["A branch is an office, location or remote-work group, such as Chennai, Madurai, Bengaluru or Remote.", "A department is the team that performs a type of work, such as Sales, Customer Support, Accounts or Operations.", "One branch can contain employees from several departments. For example, the Chennai branch may have both Sales and Support employees.", "Use names that every employee already understands. Avoid internal abbreviations unless the entire company uses them."],
          },
          {
            title: "2. Prepare the company list",
            summary: "Agree on the names before entering them into the CRM.",
            steps: ["Write down every active office or operating location.", "Add Remote as a branch only when the company wants remote employees grouped separately.", "Write down every department that needs separate employee organization or reporting.", "Remove duplicate names and choose one spelling, such as Customer Support instead of mixing Support, Customer Care and CS.", "Ask the company administrator or owner to approve the final list."],
          },
          {
            title: "3. Open Branches & Departments",
            summary: "Only an administrator with Settings access can change these choices.",
            steps: ["Sign in with the tenant administrator account.", "Select Settings in the left navigation.", "Select Branches & Departments from the Settings tabs.", "Confirm that the page shows one Branches section and one Departments section."],
            action: ["Open Branches & Departments", "/settings?tab=employee_setup"],
          },
          {
            title: "4. Add each branch",
            summary: "Enter one office, location or remote-work choice at a time.",
            steps: ["In the Branches section, select the input that shows an example such as Madurai.", "Type the complete branch name and check its spelling.", "Select Add and wait for the name to appear in the list.", "Repeat the same process for every approved branch.", "Review the final list and make sure the same location was not entered twice with different spelling."],
            note: "Use the branch name employees should select on their employee record. Do not enter a complete postal address as the branch name.",
          },
          {
            title: "5. Add each department",
            summary: "Create the teams used to organize CRM employees.",
            steps: ["In the Departments section, select the input that shows an example such as Customer Success.", "Type one approved department name.", "Select Add and wait for it to appear in the list.", "Repeat for Sales, Support, Accounts, Operations or any other real company team.", "Keep the list short and practical; create a new department only when it represents a distinct team."],
          },
          {
            title: "6. Check and correct the choices",
            summary: "Review organization choices before employee accounts are created.",
            steps: ["Read every branch and department name once more.", "If an unused choice is wrong, select its delete icon and confirm the removal.", "The CRM keeps at least one choice, so the final remaining branch or department cannot be deleted.", "Deleting a choice removes it from future employee forms only; existing employee records are not automatically changed.", "If existing employees use an old choice, edit those employee records separately before removing or replacing the choice."],
            note: "There is no rename button. To correct a name, add the correctly spelled choice, update affected employees, and then delete the old choice.",
          },
          {
            title: "7. Assign branches and departments to employees",
            summary: "The setup is complete only after each employee has the correct organization details.",
            steps: ["Open Employees from the left navigation.", "Create a new employee or edit an existing employee.", "Select the employee's real work location in Branch.", "Select the employee's team in Department.", "Choose the correct role and save the employee.", "Repeat for every employee, then verify that team lists and assignments show the expected people."],
            action: ["Open Employees", "/employees"],
          },
          {
            title: "8. Example company setup",
            summary: "Use this example as a guide, then replace it with the company's real structure.",
            steps: ["Branches: Chennai, Madurai and Remote.", "Departments: Sales, Customer Support, Accounts and Operations.", "Example employee: Anitha works from Chennai in Sales.", "Example employee: Ravi works remotely in Customer Support.", "Branch answers where the employee works; department answers what team they work in."],
          },
        ],
        note: "Set up branches and departments before inviting staff. Consistent choices make employee assignment, filtering and reporting easier to understand.",
      },
      {
        title: "Fields & Forms: complete customization guide",
        text: "This beginner-friendly guide explains every part of Fields and Forms, shows a complete example and walks an administrator from planning to a tested lead form. No technical knowledge is required.",
        guideSections: [
          {
            title: "1. First understand the five words on this page",
            summary: "Each Settings tab controls a different part of the lead process.",
            steps: ["Form: the complete page an employee fills in when creating or editing a lead. Example: Course Enquiry.", "Field: one question inside a form. Example: Student name, Phone number or Preferred course.", "Table column: one item shown across the main Leads list. Example: Name, Owner or Pipeline stage.", "Source: where the enquiry came from. Example: Website, WhatsApp, Referral or Walk-in.", "Pipeline stage: the current step in the company's process. Example: New, Contacted, Qualified, Proposal Sent, Won or Lost.", "A form collects information. A table column displays selected information. Sources and pipeline stages help staff classify and track the lead."],
          },
          {
            title: "2. Decide who should make these changes",
            summary: "One responsible administrator should control the final configuration.",
            steps: ["Use a tenant administrator account with permission to update Settings.", "Ask the sales or service manager what employees must collect from customers.", "Ask the reporting owner which details must be visible and filterable.", "Choose a quiet time for publishing when only a few employees are entering leads.", "Tell employees what will change before the new form is published."],
            note: "If buttons are disabled, the signed-in account does not have permission to update Settings. Ask the tenant administrator to review the role instead of sharing an administrator password.",
          },
          {
            title: "3. Prepare the questions on paper first",
            summary: "Do not begin by adding every possible question to the CRM.",
            steps: ["Choose one enquiry type to configure first, such as Course Enquiry, Product Enquiry or Service Enquiry.", "Write the questions an employee normally asks that customer.", "Mark a question Essential only when work cannot continue without its answer.", "Mark a question Optional when it is useful but can be collected later.", "For questions with fixed answers, write the approved choices. Example: Preferred contact method = Phone, WhatsApp or Email.", "Remove repeated questions and avoid collecting sensitive information that the business does not need."],
          },
          {
            title: "4. Follow this complete example: Course Enquiry",
            summary: "Use this sample to understand the finished result before building your own form.",
            steps: ["Form name: Course Enquiry.", "Description: Use this form when a student asks about a course, fees or admission.", "Always collect: Name, Phone, Email, Source, City and Status.", "Add a Dropdown named Preferred course with choices Digital Marketing, UI/UX Design and Data Analytics.", "Add a Dropdown named Learning mode with choices Classroom, Online and Hybrid.", "Add a Currency field named Expected budget.", "Add a Date field named Preferred start date.", "Add a Long text field named Student requirement for special questions or background details.", "Table columns: show Name, Phone, Preferred course, Owner and Pipeline stage.", "Sources: Website, WhatsApp, Instagram, Referral and Walk-in.", "Pipeline: New, Contacted, Counselling Scheduled, Qualified, Admission Confirmed, Won and Lost."],
            note: "This is an example only. Replace the names and choices with the company's real process. Do not copy fields the company will not use.",
          },
          {
            title: "5. Open Fields and Forms and learn the screen",
            summary: "The page has four tabs and three working areas inside Forms & Fields.",
            steps: ["Sign in as the tenant administrator.", "Select Settings in the left navigation.", "Select Fields and Forms.", "At the top, locate Forms & Fields, Table columns, Sources and Pipeline stages.", "Inside Forms & Fields, the left side contains Form types and Available Fields.", "The centre contains the selected form and all fields currently included in it.", "The right side contains Interactive form preview, which shows approximately what employees will fill in.", "At the top and bottom, locate Publish Lead Forms. Changes are not live for employees until they are published."],
            action: ["Open Fields and Forms", "/settings?tab=lead_customization"],
          },
          {
            title: "6. Choose whether to edit a form or create a new form",
            summary: "Use the simplest option that keeps employee work clear.",
            steps: ["Edit an existing form when the enquiry process is mostly the same and only a few questions need changing.", "Create a new form when staff ask a meaningfully different set of questions for another service.", "Example: Product Enquiry and Course Enquiry may need separate forms because product quantity and course start date are different.", "Do not create separate forms only for small choices such as Online or Classroom; use a Dropdown field inside one form.", "Keep the form list short enough that employees can quickly choose the correct form."],
          },
          {
            title: "7. Create a new form step by step",
            summary: "Start with a clear name and a description employees can understand.",
            steps: ["Open Forms & Fields.", "In the box below the Form types list, type the form name. Example: Course Enquiry.", "Select Create form.", "Select the new form from the Form types list if it is not already selected.", "Under Displayed form name, confirm the name employees should see.", "Under Description, write one sentence explaining exactly when to use the form.", "Example description: Use this form for customers asking about courses, fees or admission.", "Review the mandatory fields already placed in the new form before adding anything else."],
            note: "The CRM requires at least one form. Create a replacement before trying to delete the final remaining form.",
          },
          {
            title: "8. Add an existing available field",
            summary: "Available Fields are already known to the CRM but are not yet shown in this form.",
            steps: ["Look under Available Fields on the left.", "Find the field the company needs.", "Select the plus button beside it, or drag it into the centre form area.", "Confirm the field appears in the form and disappears from Available Fields.", "Use the numbered handle or the up and down buttons to move it to the correct position.", "Check the Interactive form preview on the right."],
          },
          {
            title: "9. Choose the correct custom-field type",
            summary: "The field type controls what kind of answer an employee can enter.",
            steps: ["Short text: one brief answer, such as Company name or Registration number.", "Long text: a paragraph or detailed note, such as Customer requirement.", "Number: a count without a currency symbol, such as Number of seats.", "Currency: a money amount, such as Expected budget or Deal value.", "Date: one calendar date, such as Preferred start date.", "Date and time: a date with a specific time, such as Counselling appointment.", "Dropdown: exactly one choice from a prepared list, such as Preferred course.", "Multiple choices: more than one prepared answer, such as Services interested in.", "Checkbox: a checked or unchecked answer, such as Brochure sent.", "Do not use Short text when staff should select from fixed choices; inconsistent spelling makes filtering and reports unreliable."],
          },
          {
            title: "10. Add a new custom field step by step",
            summary: "Create only information the company will actually use.",
            steps: ["Under Available Fields, locate New field name.", "Type a clear question name. Example: Preferred course.", "Open Field type and choose Dropdown for this example.", "Select Add custom field.", "Confirm the field appears in the centre form area.", "Edit Visible label when employees need friendlier wording, such as Which course is the student interested in?", "Enter a Placeholder only when an example helps, such as Select a course.", "Enable Required only if the lead cannot be saved or handled correctly without this answer."],
          },
          {
            title: "11. Add choices to Dropdown or Multiple choices",
            summary: "Prepared choices produce cleaner records and better reports.",
            steps: ["Open the custom Dropdown or Multiple choices field.", "Under Dropdown choices, type the first answer. Example: Digital Marketing.", "Select Add.", "Add the remaining approved answers one at a time.", "Use the up and down buttons to place the most common or most logical answer first.", "Use the delete icon only for an answer the company no longer needs.", "Select Use Yes / No when the only valid choices are Yes and No.", "Check for duplicates such as Online and Online Course before publishing."],
          },
          {
            title: "12. Understand Visible label, Placeholder and Required",
            summary: "These three settings have different purposes.",
            steps: ["Visible label is the question name shown above the input. Example: Preferred course.", "Placeholder is a temporary hint inside an empty input. Example: Select a course. It is not saved as the customer's answer.", "Required means an employee must provide an answer before completing the form.", "Use a short, direct visible label that does not need technical knowledge.", "Use a placeholder only as an example or instruction, never as important information.", "Make Name and primary contact information required according to company policy, but keep non-essential questions optional.", "Test the Required setting in the preview by leaving the field empty."],
          },
          {
            title: "13. Configure More settings in simple language",
            summary: "Open More settings only when the field needs extra behavior.",
            steps: ["Help text: a short explanation shown to the user. Example: Choose the course discussed with the student.", "Section: the heading used to group related questions. Example: Course preference.", "Active: keeps the field available for use. Turn it off only when the business no longer uses the field.", "Show in form: displays the field while an employee creates or edits a lead.", "Show in details: displays the saved answer on the lead details page.", "Table column: allows the field to appear in the main Leads table.", "Allow filtering: lets employees narrow leads using this field.", "Default value: automatically selects or enters an answer for new leads. Leave No default when the employee must make a real choice.", "Use for dashboard category breakdown: groups dashboard data by a single-select dropdown. Enable it only for an important reporting category."],
          },
          {
            title: "14. Show a field only when it is needed",
            summary: "Conditional visibility keeps the form shorter by responding to an earlier answer.",
            steps: ["Create or select the field that should sometimes be hidden. Example: Preferred course.", "Open More settings, then Conditional visibility.", "Under Show when, choose the controlling field. Example: Enquiry type.", "Choose equals.", "Choose or enter the value Education.", "In the Interactive form preview, set Enquiry type to Education and confirm Preferred course appears.", "Change Enquiry type to another value and confirm Preferred course disappears.", "Use not equals when the field should appear for every answer except one, contains when a multi-choice/text answer must contain a value, or is set when any answer is enough."],
            note: "Keep conditions simple. If staff cannot explain why a question appears, remove the condition or add clear help text.",
          },
          {
            title: "15. Arrange, preview and remove fields safely",
            summary: "The form should follow the same order as a natural customer conversation.",
            steps: ["Place Name, Phone and Email near the beginning.", "Place enquiry and requirement questions next.", "Place budget, appointment and follow-up questions after the requirement.", "Drag the numbered handle, or use the up and down buttons, to reorder a field.", "Use the Interactive form preview after every important change.", "Select Remove only when a field should no longer appear in this form.", "Mandatory fields show a Mandatory badge and cannot be removed because CRM features depend on them.", "Existing lead records keep previously saved data when a field is removed from a form."],
          },
          {
            title: "16. Configure the Leads table columns",
            summary: "Show only the information employees need while scanning the Leads list.",
            steps: ["Open Table columns.", "Read each Column label and its Visible checkbox.", "Keep the lead Name visible; the CRM protects this column.", "Enable Visible for daily information such as Phone, Owner, Pipeline stage and Next follow-up.", "Disable Visible for information that makes the table crowded. This hides the column but does not delete saved data.", "Change a Column label only when the new wording is clearer to every employee.", "Use the up and down buttons to move the most useful columns toward the beginning.", "Publish, then open Leads and confirm the table is easy to scan without horizontal clutter."],
          },
          {
            title: "17. Configure lead Sources",
            summary: "Sources tell the company which channels generate enquiries.",
            steps: ["Open Sources.", "In Add a new source, type one real channel such as Instagram and select Add source.", "Use Display name to correct or clarify how a source appears to employees.", "Keep Active checked while employees may select that source.", "Use the up and down controls to place common sources first.", "Keep at least one source in the workspace.", "Before removing a source, check existing leads and reports that use it.", "Tell employees to choose the true source rather than the first source in the list."],
            note: "Good source list: Website, WhatsApp, Instagram, Referral and Walk-in. Poor source list: Online, Internet, Web and Website, because those choices overlap and damage reporting.",
          },
          {
            title: "18. Configure Pipeline stages",
            summary: "The pipeline shows where each lead is between first enquiry and final outcome.",
            steps: ["Open Pipeline stages.", "Write the company's actual process in order before editing.", "Select Add stage and enter one working step, such as Counselling Scheduled or Proposal Sent.", "Select Add to place it in the pipeline.", "Click a stage name to correct its wording.", "Drag a stage or use the up and down controls to put stages in working order.", "Review the Live preview on the right.", "Keep New, Won and Lost; they are protected because reports and automations depend on them.", "When removing another stage, read the warning: leads currently in that stage will move to New.", "Select Publish changes and confirm the status changes from Unpublished changes to All changes published."],
          },
          {
            title: "19. Know what Cancel, Restore and Publish do",
            summary: "These buttons do not have the same effect.",
            steps: ["Cancel discards the current unpublished edits and returns to the last published configuration.", "Publish Lead Forms saves form, field, table-column and source changes for the team.", "Publish changes saves pipeline-stage changes for the team.", "Wait for the success message before closing or refreshing the page.", "Restore All Defaults replaces the workspace customization with the CRM's original default setup.", "Use Restore All Defaults only when the company deliberately wants to remove its custom setup; it is not a normal Cancel button."],
            note: "If you are unsure, select Cancel. Do not select Restore All Defaults simply to leave the page.",
          },
          {
            title: "20. Publish and complete a real test",
            summary: "A successful publish message is not enough; test the employee experience.",
            steps: ["Select Publish Lead Forms or Publish changes, depending on the tab.", "Wait for the success message.", "Open Leads and select Add lead.", "Choose the form you edited.", "Confirm the displayed name and description help the employee choose correctly.", "Check field order, labels, placeholders, dropdown choices and help text.", "Try saving without a required answer and confirm the form asks for it.", "Test every conditional field with an answer that shows it and an answer that hides it.", "Create one clearly named test lead using non-sensitive information.", "Confirm its saved details, source, pipeline stage and visible table columns.", "Delete or retain the test lead according to company policy, then ask one staff member to repeat the test."],
            action: ["Test the published form in Leads", "/leads"],
          },
          {
            title: "21. Change a live form without confusing staff",
            summary: "Small, announced changes are safer than rebuilding everything at once.",
            steps: ["Write down the requested change and the business reason.", "Check whether an existing field can be reused before creating another field.", "Avoid renaming a field to a completely different meaning because old and new answers may then be misunderstood.", "Make one small batch of edits.", "Preview and publish the batch.", "Test one new lead and one existing lead.", "Tell employees what changed, when it becomes active and which form they should use.", "Review records after the first working day to catch incorrect choices early."],
          },
          {
            title: "22. Delete a form only after checking its data",
            summary: "The delete window contains one safe option and one permanent data-deletion option.",
            steps: ["Confirm the form is no longer used and that another form will remain available.", "Select the delete icon beside the form.", "To stop future use while preserving records, leave Also delete the form data unchecked and select Delete form.", "With that safer option, existing leads, table columns and saved values remain available; only the form is hidden from future use.", "Select Also delete the form data only after the company data owner approves permanent deletion.", "That option permanently deletes every lead and associated CRM record created with the form.", "Export or retain records required by company policy before permanent deletion.", "If there is any uncertainty, select Cancel and request a review."],
            note: "Delete form and data cannot be treated as an undoable cleanup action. It is destructive and may not be recoverable.",
          },
          {
            title: "23. Fix common beginner problems",
            summary: "Check these items before reporting that Fields and Forms is not working.",
            steps: ["My changes are missing in Leads: return to Settings and select Publish Lead Forms or Publish changes.", "I cannot edit anything: confirm the account is an administrator with Settings update permission.", "A field is not visible: confirm Active and Show in form are enabled, then check its conditional visibility rule.", "A dropdown is empty: add at least one active choice and publish again.", "The form cannot be deleted: the workspace must keep at least one form, so create another form first.", "A mandatory field cannot be removed: it is protected because core CRM features use it.", "A removed field's old data still exists: removing it from the form does not erase existing lead records.", "A deleted pipeline stage changed leads to New: this is the expected safety behavior shown in the removal warning.", "The table is crowded: hide unnecessary columns; hiding a column does not delete data.", "I made incorrect unpublished edits: select Cancel to return to the last published configuration."],
          },
        ],
        note: "Recommended order for a new tenant: create one form, add only essential fields, configure choices, preview, publish, test with one non-sensitive lead, train one staff member and then build the next form.",
      },
      {
        id: "ai-followups-complete-guide",
        title: "AI Follow-ups: complete setup and operating guide",
        text: "AI Follow-ups helps your team continue lead conversations at the right time. It prepares or sends follow-up messages according to the lead's temperature, the company's working schedule and the safety limits selected by an administrator. Use this guide from initial setup through daily monitoring.",
        guideSections: [
          {
            title: "1. Understand what AI Follow-ups does",
            summary: "It supports consistent follow-up; it does not replace employee judgment or customer consent.",
            steps: ["Hot, Warm and Cold leads may follow different waiting periods.", "The CRM uses saved lead details and approved sequence content to prepare the next message.", "The policy decides when outreach may run, which channel it uses and when it must stop.", "Employees still review lead status, customer replies, failed delivery and inappropriate content.", "A customer reply, opt-out, completed sale or disqualified lead should end or pause unnecessary outreach."],
          },
          {
            title: "2. Complete the prerequisites",
            summary: "The automation needs accurate lead data, an available plan feature and a working delivery channel.",
            steps: ["Sign in as the tenant administrator or a role permitted to update Settings.", "Confirm the current plan includes AI Follow-ups.", "For WhatsApp delivery, complete the WhatsApp Business connection in Settings > Company & Integrations.", "For email delivery, connect the company Gmail account using its app password.", "Confirm leads have a real name, valid phone or email, correct owner, temperature and status.", "Confirm the company has permission to contact each lead through the selected channel."],
            note: "Do not enable automation using demonstration credentials, personal mailboxes or customer records without valid communication consent.",
          },
          {
            title: "3. Open the policy and keep automation paused",
            summary: "Configure and review every rule before allowing live outreach.",
            steps: ["Open Settings from the sidebar.", "Select AI Follow-ups.", "Confirm the heading says AI Follow-up Policy.", "Set the main switch to Automation paused while preparing the policy.", "Ask the sales or service owner to approve the planned timing and limits."],
            action: ["Open AI Follow-up Policy", "/settings?tab=ai_followups"],
          },
          {
            title: "4. Set the lead cadence",
            summary: "Cadence is the number of days the CRM waits before the next follow-up for each lead temperature.",
            steps: ["Set Hot to the waiting period for high-interest leads.", "Set Warm to the period for interested leads who need more time.", "Set Cold to a longer period for low-intent or re-engagement leads.", "Use conservative intervals that match the company's real customer-contact policy.", "Avoid setting every temperature to the shortest interval; frequent messages can frustrate customers and increase opt-outs."],
          },
          {
            title: "5. Set operating hours and working days",
            summary: "The operating window prevents normal automated outreach outside the company's chosen schedule.",
            steps: ["Choose the local Start time and End time when customers may be contacted.", "Select only the working days used by the company.", "Check public holidays and temporary closures separately because normal weekly days may still be selected.", "Confirm the workspace and employee devices use the expected local time before testing."],
          },
          {
            title: "6. Add safety limits",
            summary: "Safety limits prevent an endless or overly aggressive sequence.",
            steps: ["Set Maximum follow-ups to the largest number of outreach attempts permitted for one lead; zero disables outreach.", "Set Stop after no response to end a sequence after the chosen number of unanswered attempts; zero allows the sequence to continue until the maximum count.", "Begin with a small limit for the first live test.", "Document who may resume a paused lead and what evidence is required.", "Never resume outreach after an opt-out or when the lead must no longer be contacted."],
          },
          {
            title: "7. Choose delivery and review the AI setting",
            summary: "Select only a channel that is connected and monitored by the company.",
            steps: ["Choose WhatsApp when the workspace has a working Meta connection and eligible message content.", "Choose Email when the company Gmail connection is active and the lead has a valid email address.", "Leave the AI model at the approved default unless DigiDARA support or the company's technical owner provides a replacement.", "Make sure an employee monitors replies on the selected channel."],
          },
          {
            title: "8. Review the ten-message sequence",
            summary: "Sequence messages should sound appropriate at every stage and use only supported placeholders.",
            steps: ["Open AI Follow-ups from the sidebar and select Manage templates when available.", "Review both the Hot and Warm message sequences from Message 1 through Message 10.", "Check placeholders such as lead name, service and owner name using the sample preview.", "Remove promises, prices or claims that are not approved by the company.", "Deactivate an unsuitable message or save the corrected text before testing."],
            action: ["Open AI Follow-ups", "/ai-followups"],
          },
          {
            title: "9. Test with one safe lead",
            summary: "A controlled test protects customers and confirms that timing, content and delivery work together.",
            steps: ["Create or choose one clearly identified non-sensitive test lead controlled by the company.", "Give it the intended temperature, valid contact information and an owner.", "Open the lead in AI Follow-ups and select Generate next message.", "Read the complete generated message and correct it before sending.", "Send only to the approved test destination and confirm the provider accepted and delivered it.", "Check that the follow-up history and next scheduled time are correct."],
            note: "Run due now can process every eligible due lead within your permitted scope. Use it only after reviewing the Due now count and completing the single-lead test.",
          },
          {
            title: "10. Enable and monitor daily operation",
            summary: "Turning automation on is the beginning of supervision, not the end of setup.",
            steps: ["Return to Settings > AI Follow-ups, change the switch to Automation enabled and select Save Policy.", "Open AI Follow-ups daily and review Active leads, Due now, Messages sent, Failed and Paused or stopped.", "Use filters for temperature, owner, due time and status to investigate a smaller group.", "Open delivery history to compare WhatsApp and email results for each attempt.", "Pause a lead when a human conversation needs to take over; resume only when continued outreach is appropriate.", "Update the lead status after a reply, conversion, loss or opt-out so reports and stop decisions remain accurate."],
          },
          {
            title: "11. Fix common AI Follow-up problems",
            summary: "Check the policy, lead and delivery channel before attempting another send.",
            steps: ["No leads are due: check whether automation is enabled, the lead has follow-ups enabled, the temperature has a cadence and the current time is inside the operating window.", "A message is skipped or stopped: open the lead and read its stop reason before changing anything.", "WhatsApp fails: confirm the connection, recipient phone format, consent and provider/template requirements.", "Email fails: confirm Gmail is connected, the address is valid and the app password has not been revoked.", "The message is inaccurate: correct the lead data or approved sequence text, then generate a new preview.", "Repeated failures: pause the affected lead or policy and contact support with the time and error message, never with passwords or tokens."],
          },
        ],
        troubleshooting: [
          ["AI Follow-ups is not visible", "The current plan or signed-in role may not include the feature. Ask an administrator to review Plan & Billing and role permissions."],
          ["Save Policy is unavailable", "The account needs Settings update permission. Do not share an administrator password; request the correct role access."],
          ["The lead cannot be sent", "Read the lead's stop reason and verify consent, contact details, channel connection and current lead status."],
          ["Messages are being sent too often", "Pause automation immediately, increase the cadence and reduce the maximum/no-response limits before enabling it again."],
        ],
        note: "Recommended first launch: one approved test lead, a small follow-up limit, working-hours delivery, daily review for the first week and gradual expansion only after results are correct.",
      },
      {
        id: "roles-permissions-complete-guide",
        title: "Roles & Permissions: complete access-control guide",
        text: "A role is a reusable job-access profile. Permissions decide which CRM pages people with that role can open and which actions they can perform. Correct roles protect customer data, prevent accidental changes and make each employee's workspace easier to understand.",
        guideSections: [
          {
            title: "1. Understand roles and permissions",
            summary: "Employees receive access through their assigned role rather than through a separate copy of settings for every person.",
            steps: ["A role groups access for a job, such as Sales Executive, Team Leader or Support Agent.", "Page access controls whether the page appears and can be opened.", "Action permissions control operations such as create, update, delete, assign, send, run or manage, depending on the page.", "Changing a role affects every active employee assigned to it.", "Plan limits still apply even when a permission is enabled."],
          },
          {
            title: "2. Know why permission control is important",
            summary: "Good access control reduces mistakes without preventing employees from completing their work.",
            steps: ["Employees see fewer unrelated pages and can focus on their responsibilities.", "Sensitive areas such as billing, integrations, employees and permissions remain limited to trusted administrators.", "Delete, bulk messaging, automation and assignment actions can be restricted separately from viewing.", "When someone changes job or leaves the company, their access can be changed quickly.", "Permission changes provide a repeatable company policy instead of relying on verbal instructions."],
          },
          {
            title: "3. Plan roles before configuring the CRM",
            summary: "Write the job requirements first so access is not granted by guesswork.",
            steps: ["List each job title that will use the CRM.", "For every job, list the pages required for normal daily work.", "For each page, list whether the person must only view or also create, update, delete, assign, send, run or manage.", "Separate duties that carry higher risk, such as deleting records, sending bulk messages, changing integrations or managing employees.", "Ask the department owner and data owner to approve the list."],
            note: "Use least privilege: begin with the minimum access needed and add a permission only when there is a clear work reason.",
          },
          {
            title: "4. Understand the protected Administrator role",
            summary: "Administrator access is intentionally protected so the tenant cannot lose all management access.",
            steps: ["The Administrator role includes every page and action and cannot be reduced from the permission screen.", "Do not use Administrator as the normal role for sales, support or operations staff.", "Keep administrator accounts limited to trusted people responsible for company-wide setup and access.", "The CRM prevents unsafe actions such as removing the final administrator or accidentally disabling your own required administrator access."],
          },
          {
            title: "5. Create a new role",
            summary: "Create reusable custom roles from the Employees workspace when the plan supports them.",
            steps: ["Open Employees and select the Roles tab.", "Select Add role.", "Enter a clear job-based role name, such as Sales Manager, and a short description of its responsibility.", "Choose the closest existing role under Start from so you do not configure every permission from zero.", "Review every copied permission; a template is only a starting point.", "Select Create role and wait for the success message."],
            action: ["Open Employee Roles", "/employees?tab=roles"],
            note: "If Add role shows Premium, the current plan can configure the included Administrator and Staff roles but cannot create a custom role until the feature is available.",
          },
          {
            title: "6. Configure page and action permissions",
            summary: "Enable the page first, then grant only the actions that the role needs.",
            steps: ["Open Settings > Permissions and choose the role from Access roles.", "For each required page, enable Page access.", "Enable the necessary actions shown for that page; unavailable actions remain disabled when page access is off.", "Use View for read-only work, Create for new records, Update for editing, Delete only for approved record removal and Assign or Manage only for supervisory duties.", "Treat Send, Run and automation-related permissions as customer-impacting access.", "Review the enabled-page total and assigned-user count, then select Save Role Access."],
            action: ["Open Permissions", "/settings?tab=permissions"],
          },
          {
            title: "7. Use sensible access examples",
            summary: "These examples are starting points and must be adjusted to the company's real process.",
            steps: ["Sales staff: Leads, Customers, Tasks and permitted communication actions for their assigned work.", "Sales manager: staff access plus assignment, team reporting and approved campaign or follow-up supervision.", "Support staff: Customers, Tasks and Customer Communication without billing, integration or permission management.", "Marketing staff: permitted lead viewing, templates and campaigns without employee or billing administration.", "Accounts or owner: only the finance, reports and management pages required by company policy."],
          },
          {
            title: "8. Assign the role to an employee",
            summary: "Creating a role does not affect anyone until it is assigned.",
            steps: ["Open Employees and select Team.", "Open the intended employee and choose Edit.", "Select the approved role, branch and department.", "Save the employee and wait for confirmation.", "Never assign a more powerful role simply to make a missing button appear; correct the specific role permission instead."],
          },
          {
            title: "9. Test the role before wider use",
            summary: "A successful save does not prove that the employee experience is correct.",
            steps: ["Assign the role to one suitable test employee.", "Ask that employee to sign out and sign in again when necessary.", "Confirm required sidebar pages are visible and unrelated pages are absent.", "Open each required page and test the permitted buttons with non-sensitive sample data.", "Confirm restricted actions such as Delete, billing, integrations and employee management are unavailable.", "Correct the role and repeat the test before assigning it to more employees."],
          },
          {
            title: "10. Change access safely",
            summary: "Treat permission changes like a company-policy change because they can affect several users immediately.",
            steps: ["Check the role's assigned-user count before editing it.", "Record why the access change is required and obtain approval for higher-risk permissions.", "Make the smallest necessary change and select Save Role Access.", "Tell affected employees what changed.", "Test one account and review the role again after the first working day."],
          },
          {
            title: "11. Remove employee or role access safely",
            summary: "Deactivate employee access promptly and delete roles only after checking who uses them.",
            steps: ["For an employee who leaves, first reassign open leads, customers and tasks.", "Deactivate the employee account so it can no longer sign in.", "Before deleting a custom role, check its active and total user counts.", "Move remaining employees to the correct replacement role.", "Read the deletion confirmation carefully; deleting a custom role is permanent and assigned employees may be moved to Staff.", "Never delete a role merely to hide it from the list when employees or company records still depend on it."],
          },
          {
            title: "12. Fix common permission problems",
            summary: "Most missing-page problems are caused by role assignment, page access, action access or plan availability.",
            steps: ["A page is missing: confirm the employee has the intended role and that Page access is enabled.", "A button is missing: confirm the action permission is enabled for that page.", "A checkbox is unavailable: enable the page first; action access requires page access.", "A feature is still unavailable: check Plan & Billing because permissions cannot unlock a feature outside the current plan.", "Changes appear not to apply: confirm Save Role Access succeeded, then ask the employee to refresh or sign in again.", "The Permissions tab is missing: the signed-in account does not have permission-management access; use an authorized administrator account."],
          },
        ],
        troubleshooting: [
          ["Add role is unavailable", "Custom roles require the applicable plan. The included Staff role can still be configured by an authorized administrator."],
          ["The Administrator role cannot be edited", "This is expected protection. Create or configure a less powerful role for normal employee work."],
          ["An employee sees too much", "Remove the unnecessary action or page from the assigned role, save it and retest immediately."],
          ["Several employees changed at once", "They share the same role. Review the assigned-user count before changing shared role access."],
        ],
        note: "Recommended rollout: design roles on paper, create the least-powerful useful role, test it with one employee, obtain manager approval and only then assign it to the wider team.",
      },
      {
        title: "Navigation, search, alerts and account menu",
        text: "The left navigation opens CRM modules. The top search finds supported records. The bell shows notifications. The moon or sun changes theme. Your profile menu contains profile, Settings when permitted, Help, legal policies, support, bug reporting and Log Out.",
        note: "Use Log Out on shared computers. Closing the browser alone may leave the session active.",
      },
      {
        title: "What the common buttons do",
        text: "Buttons use the same meaning across the CRM. Access to a button can still depend on your role.",
        steps: ["Add or Create opens a new blank record; nothing is stored until you save.", "Save applies the current changes. Wait for the success message before leaving the page.", "Edit changes an existing record. Cancel discards the unfinished edit.", "Delete removes the selected item after confirmation; read the confirmation because some deletions can also remove related data.", "Import adds many records from a supported file. Export downloads the permitted records for review or backup.", "Refresh reloads current server data. Restore defaults replaces customization with the original workspace choices.", "Publish makes saved form configuration available to CRM users; saving a draft alone may not change the live form."],
      },
    ],
  },
  {
    id: "daily-work",
    title: "Leads",
    summary: "Understand required fields, add leads correctly, update the pipeline and prevent duplicate records.",
    articles: [
      {
        title: "Mandatory lead fields: what must be entered",
        text: "The form shows an asterisk (*) beside every mandatory field. Required fields can differ between tenants and between lead forms.",
        guideSections: [
          {
            title: "Always required for a new standard workspace",
            summary: "These two identity fields cannot be skipped on a standard new lead form.",
            steps: ["Name: enter the person's or business contact's recognizable name.", "Phone Number: enter a real reachable number with the correct country code.", "For CSV import, Name and Phone Number are the only universally required data columns."],
          },
          {
            title: "Required when your administrator marks them with *",
            summary: "Your tenant may require more information to match its business process.",
            steps: ["Common examples are Email, Source, Status, City, Notes, Assigned Staff, service interest or a custom field.", "Conditional fields become mandatory only when the related answer makes them visible.", "When Status is Lost, Why Lost is required; if Other is selected, Why Lost Details is also required.", "When Status is Won, required Customer information must also be completed before conversion."],
          },
        ],
        note: "Follow the asterisks on the selected form. If an expected field is absent, an administrator must open Settings > Fields and Forms, update the correct form and publish it.",
      },
      {
        title: "Add one lead manually: complete steps",
        text: "Use this process for a single enquiry. Nothing is saved until the final Add Lead button succeeds.",
        guideSections: [
          {
            title: "1. Check for an existing record",
            summary: "Prevent duplicate work before opening the form.",
            steps: ["Open Leads.", "Search the phone number first, then the email address when available.", "Clear old filters if the record does not appear.", "If the same person and opportunity already exists, open and edit that lead instead of creating another."],
          },
          {
            title: "2. Open the correct lead form",
            summary: "The selected form controls which questions appear.",
            steps: ["Select Add lead in the upper-right area.", "Choose the correct form, such as Lead, Course, Internship or Project, when multiple choices are available.", "Read the form description before entering information."],
          },
          {
            title: "3. Enter accurate information",
            summary: "Complete the mandatory fields first, then add information that helps the next employee.",
            steps: ["Enter Name and Phone Number.", "Complete every visible field marked with *.", "Select the true Source instead of guessing, because reports use it.", "Choose the responsible Assigned Staff member when assignment is available.", "Use Status New for a new enquiry unless work has already progressed.", "Add useful Notes, service interest and next follow-up information.", "Record Marketing consent or WhatsApp opt-in only when the customer actually provided it."],
          },
          {
            title: "4. Save and verify",
            summary: "Confirm the record before starting communication.",
            steps: ["Select Add Lead, or Add Lead and Send Message only when WhatsApp consent is recorded and messaging is intended.", "Wait for the Lead added success message.", "Search for the saved name or phone number.", "Open the lead and verify the owner, source, status, notes and contact details."],
            action: ["Add a lead", "/leads"],
          },
        ],
      },
      {
        title: "Update, assign and move a lead through the pipeline",
        text: "Update the same lead after every meaningful call, meeting or message so the pipeline and reports remain trustworthy.",
        steps: ["Open the lead and select Edit.", "Correct contact or service information instead of creating a replacement record.", "Assign one responsible staff member when your permission allows it.", "Move Status from New to Contacted or Qualified only when the real outcome supports it.", "Add the next follow-up date and useful notes after each interaction.", "Choose Lost only with the correct reason. Choose Won only after the business outcome is confirmed.", "Save and wait for the success message before leaving."],
        note: "Table and Pipeline are two views of the same records. Moving a lead in Pipeline changes its status; it does not create another lead.",
      },
      {
        title: "Import leads safely from CSV",
        text: "Use Import CSV for many leads. Always use the template downloaded for the selected form because each tenant can have different fields.",
        steps: ["Open Leads and select Import CSV.", "Choose the lead form that matches the data.", "Download that form's CSV template and keep its first header row unchanged.", "Enter one lead per row. Name and Phone Number are required; other columns are optional unless the import screen states otherwise.", "Use only valid dropdown choice names or identifiers and separate multiple choices with |.", "Upload the completed file while the same form remains selected.", "Correct every reported validation issue before importing again.", "After success, search a few imported phone numbers and verify the saved values."],
        note: "Imported leads start at New. Importing does not send external messages. Search and clean the file first to reduce duplicates.",
      },
      {
        title: "Lead checks before moving to Customers",
        text: "A lead should become a customer only after the opportunity is genuinely won and the customer record will be usable.",
        steps: ["Confirm the person's name and reachable phone number.", "Confirm the service or product they purchased.", "Correct the email, company and assigned employee where applicable.", "Finish required customer fields shown after selecting Won.", "Record the final notes or commercial outcome.", "Set Status to Won and save.", "Open Customers and confirm that the converted record appears once."],
        action: ["Continue to the Customers guide", "/help-center?section=customers"],
      },
    ],
  },
  {
    id: "customers",
    title: "Customers",
    summary: "Convert won leads, configure customer details and manage the ongoing relationship correctly.",
    articles: [
      {
        title: "How a lead becomes a customer",
        text: "DigiDARA CRM does not provide a separate Add Customer button. A customer is created from an existing lead so the original source, owner and history remain connected.",
        guideSections: [
          {
            title: "1. Prepare the lead",
            summary: "Make sure the record is complete before conversion.",
            steps: ["Open Leads and find the correct record.", "Open Edit and verify Name, Phone, Email, Assigned Staff and service information.", "Add final notes describing the confirmed outcome.", "Do not create another lead for the same person."],
          },
          {
            title: "2. Change the lead to Won",
            summary: "Won is the conversion action in this CRM.",
            steps: ["Change Status to Won or move the lead to Won in Pipeline view.", "If Customer information appears, complete every field marked with *.", "Save the lead and wait for the converted-to-customer success message.", "The original lead remains in Leads with Won status for reporting and history."],
          },
          {
            title: "3. Verify the customer",
            summary: "Confirm that conversion created one usable customer record.",
            steps: ["Open Customers.", "Search the customer's name, phone number or email.", "Open the customer and check its contact details, service and Assigned Staff.", "If the customer is missing, return to the lead and confirm its status saved as Won."],
            action: ["Open Customers", "/customers"],
          },
        ],
      },
      {
        title: "Configure and edit customer details",
        text: "Customer information comes from the won lead. Authorized users can then maintain the ongoing relationship from the Customer details panel.",
        steps: ["Open Customers and select the required customer row.", "In Overview, select Edit all fields.", "Complete the mandatory Name, Phone and Service fields.", "Update optional Email, Company, Customer value, Last contacted and Rating when known.", "Choose the correct Relationship status: Active, Follow-up needed or Inactive.", "Change Assigned Staff only when you have assignment permission.", "Complete any tenant customer fields that appear.", "Select Save changes and wait for the database-saved confirmation."],
        note: "There is no separate customer-form setup screen in the current interface. Configure lead capture correctly in Settings > Fields and Forms, then maintain converted customer details here.",
      },
      {
        title: "Use the Customer 360 record",
        text: "The customer drawer keeps relationship information together so staff can understand what happened and what must happen next.",
        steps: ["Overview shows contact details, health, open tasks and the next action.", "Activity shows the connected timeline from the lead and customer relationship.", "Work & notes shows tasks and allows authorized users to add call, meeting, risk, success or general notes.", "Files accepts supporting documents up to 5 MB; add a useful description and never upload passwords or access tokens.", "After a call or meeting, update Last contacted and add the outcome as a note."],
      },
      {
        title: "Find, filter and review customers",
        text: "Use customer views to find the correct relationship and identify work that needs attention.",
        steps: ["Search by name, phone number or email.", "Use All customers or the available business-category segment.", "Select Active Customers for current relationships.", "Select Follow-up Needed for records intentionally waiting for another action.", "Select Contact Overdue to find active or follow-up customers without contact for seven or more days.", "Use Export only when your role permits it and protect the downloaded customer data."],
      },
      {
        title: "Create the next customer task",
        text: "Every promised call, document, meeting or service action should become a dated task rather than remaining only in a note.",
        steps: ["Open Tasks and select New task.", "Write a specific action in Task title.", "Set Related to as Customer and enter the same customer name.", "Assign the responsible employee, choose a due date and set the priority.", "Add instructions and the expected result.", "Save the task, then verify it appears in List and Calendar views."],
        action: ["Continue to the Tasks guide", "/help-center?section=planning"],
      },
    ],
  },
  {
    id: "planning",
    title: "Tasks and calendar",
    summary: "Create clear assigned work, use mandatory fields correctly and track every commitment to completion.",
    articles: [
      {
        title: "What is a task and what is mandatory?",
        text: "A task is a clear piece of work that must be completed by a responsible person on or before a due date.",
        guideSections: [
          {
            title: "Always required",
            summary: "These values make the work understandable and measurable.",
            steps: ["Task title: state the action, such as Call Priya about the proposal.", "Due date: choose the real commitment date.", "For managers, Assign to is required. For staff without assignment permission, the CRM assigns the task to themselves."],
          },
          {
            title: "Required only in some cases",
            summary: "The form asks for more information when the task is connected to a record.",
            steps: ["When Related to is Lead, Lead name is required.", "When Related to is Customer, Customer name is required.", "Any tenant task field marked with * is also required.", "Reminder, instructions and expected result are optional but strongly recommended for important work."],
          },
        ],
      },
      {
        title: "Create and assign a task: complete steps",
        text: "Use New task for a follow-up, customer promise or internal action. Nothing is saved until Add task or Assign task succeeds.",
        steps: ["Open Tasks in List view.", "Select New task.", "Enter a short action-based Task title.", "Managers select the responsible employee in Assign to.", "Choose the Due date and High, Medium or Low priority.", "Choose Internal work, Lead or Customer under Related to.", "When Lead or Customer is selected, enter the matching record name.", "Add a reminder when the employee should receive an alert.", "Write the context and expected result in Instructions.", "Complete any additional required tenant fields.", "Select Assign task or Add task and wait for the success message.", "Find the saved task under Team open or My open tasks."],
        action: ["Open Tasks", "/tasks"],
      },
      {
        title: "Update, complete or delete a task",
        text: "Keep the task accurate while work is open and preserve completed work as history.",
        steps: ["Select the Edit icon or open an editable task row.", "Change the owner, due date, priority, relation or instructions when the plan changes.", "Select Save changes and confirm the update appears.", "Use Complete only after the promised action is actually finished.", "Review Completed tasks instead of deleting them merely to clean the list.", "Use Delete only for an incorrect or unnecessary task; deletion cannot be undone."],
      },
      {
        title: "Use task filters for daily work",
        text: "The task counters and filters answer different operational questions.",
        steps: ["My open tasks shows unfinished work assigned to you.", "Team open shows all accessible unfinished work for managers.", "Due today shows work that must be completed today.", "Upcoming shows future dated work.", "Overdue shows unfinished tasks whose due date has passed.", "Completed provides work history and proof of execution."],
      },
      {
        title: "Use Calendar view inside Tasks",
        text: "Calendar is a view inside Tasks, not a separate work area. It displays tasks by due date so the team can understand workload and avoid missed commitments.",
        steps: ["Open Tasks and select Calendar beside List.", "Move between dates to review scheduled work.", "Select a day or task to review its details when available.", "Return to List to create or edit the underlying task.", "Correct the task due date when it appears on the wrong calendar day.", "Use reminders for time-sensitive work; a due date alone controls the calendar day."],
        action: ["Open Task Calendar", "/tasks?display=calendar"],
      },
      {
        title: "Task permissions and common problems",
        text: "Task buttons and visibility depend on the employee's role and assignment scope.",
        steps: ["New task missing: ask an administrator to check Tasks > Create permission.", "Assign to missing: the account does not have Tasks > Assign permission and can create work only for itself.", "Edit, Complete or Delete missing: ask the administrator to check the matching task action permission.", "A task is not visible: clear filters, check Completed and confirm who owns the task.", "A task is on the wrong calendar day: edit its Due date.", "A lead or customer task lacks context: edit Related to, record name and Instructions."],
      },
    ],
  },
  {
    id: "communication",
    title: "Customer Communication and WhatsApp",
    summary: "Send safe customer WhatsApp updates, review delivery results and keep bot conversations connected to CRM records.",
    articles: [
      {
        title: "Before sending a customer WhatsApp message",
        text: "Complete these checks before using Customer Communication. They prevent messages from going to the wrong person and explain why a send button may be unavailable.",
        guideSections: [
          {
            title: "1. Confirm the workspace connection",
            summary: "Customer Communication needs the tenant's working WhatsApp Business connection.",
            steps: ["Ask an administrator to open Settings > Company & Integrations.", "Confirm WhatsApp Business shows as connected for this workspace.", "If setup is incomplete, finish the guided connection before attempting a message.", "Never paste Meta access tokens into a message, note or support screenshot."],
            action: ["Open Company & Integrations", "/settings?tab=integrations#whatsapp-integration"],
          },
          {
            title: "2. Confirm access and customer information",
            summary: "The sender must have permission and the customer must have usable contact data.",
            steps: ["Confirm your role includes Communication > Send permission.", "Open Customers and verify the correct name and WhatsApp phone number.", "Check the country code and remove an old or shared number before sending.", "Confirm that the customer may legally receive the intended message and has not opted out."],
          },
          {
            title: "3. Choose the correct communication area",
            summary: "The two WhatsApp pages serve different purposes.",
            steps: ["Use Customer Communication to send a single or bulk customer update.", "Use WhatsApp messages to read chatbot conversations, AI summaries and sync chatbot contacts to Leads.", "Use Lead Campaigns for planned outreach to a filtered lead audience.", "Use Settings > WhatsApp Templates to create or synchronize Meta-approved templates."],
          },
        ],
        note: "Only contact people who may legally receive the message. Do not include passwords, access tokens, payment-card data or unnecessary sensitive information.",
      },
      {
        title: "Send a WhatsApp update to one customer",
        text: "Use Single customer when an update is intended for one existing customer. The CRM shows a personalized preview before the message is sent.",
        guideSections: [
          {
            title: "1. Select the correct customer",
            summary: "Search carefully so the update is not sent to another person with a similar name.",
            steps: ["Open Customer Communication.", "Keep Single customer selected.", "Search by customer name, phone number or service.", "Use All, Active or Follow-up to narrow the list.", "Select the customer and verify the displayed phone number and service."],
          },
          {
            title: "2. Prepare and review the update",
            summary: "Start with the closest utility update, then make the wording specific and useful.",
            steps: ["Choose Customer update, Appointment reminder or Important notice.", "Edit the Status update text when necessary.", "Read the preview and confirm the customer's name and service appear correctly.", "Keep the message factual, short and relevant to the existing customer relationship."],
          },
          {
            title: "3. Send and verify",
            summary: "Treat the delivery history as the final confirmation.",
            steps: ["Select Send WhatsApp once.", "Wait until the success or error message appears.", "Open Recent customer WhatsApp messages and find the customer.", "If the result is Failed or Skipped, correct the cause before attempting another send."],
            action: ["Open Customer Communication", "/communication"],
          },
        ],
      },
      {
        title: "Send a personalized update to multiple customers",
        text: "Use Bulk customers only when every selected customer should receive the same type of update. The CRM sends a separate personalized message to each customer.",
        guideSections: [
          {
            title: "1. Build a careful recipient list",
            summary: "A search or status filter changes which customers Select shown will include.",
            steps: ["Open Customer Communication and select Bulk customers.", "Search by customer, phone or service, then filter by All, Active or Follow-up.", "Select customers individually, or use Select shown only after reviewing every visible record.", "Check the selected total and clear any customer who should not receive the update."],
          },
          {
            title: "2. Personalize and preview",
            summary: "Supported placeholders are replaced independently for each selected customer.",
            steps: ["Choose the closest message template.", "Use {name}, {phone}, {email} or {service} only where the value makes sense.", "Read the preview for a selected customer and check that no placeholder remains unresolved.", "Do not write private information that is not necessary for every recipient."],
          },
          {
            title: "3. Send once and review the result",
            summary: "The completion message separates successful, skipped and failed recipients.",
            steps: ["Select Send to customers once and wait for the bulk result.", "Compare Sent, Skipped and Failed totals with the intended audience.", "Use Delivery History to identify each unsuccessful recipient.", "Correct only the affected customer records; do not resend the full audience when most messages succeeded."],
            action: ["Open Customer Communication", "/communication"],
          },
        ],
        note: "Bulk messaging is not a shortcut around consent or WhatsApp policy. A valid phone number does not by itself mean that a customer is eligible for every message.",
      },
      {
        title: "Understand message personalization and previews",
        text: "Personalization inserts existing customer information into a reusable message. Always verify the stored customer data because the preview uses the same values that will be sent.",
        steps: ["Use {name} for the customer name, {phone} for the saved phone number, {email} for the saved email and {service} for the customer's service.", "Keep each placeholder exactly as displayed, including the braces.", "Select a customer before trusting the preview.", "If a value is blank or incorrect, update the customer record first and then reload Customer Communication.", "Read the final wording as the customer would receive it before selecting Send."],
        note: "Personalization does not confirm that the underlying data is correct. The sender remains responsible for checking the recipient and final message.",
      },
      {
        title: "Read delivery history and fix unsuccessful messages",
        text: "Recent customer WhatsApp messages records the recipient, message, sending time and latest result. Review it before resending anything.",
        guideSections: [
          {
            title: "Sent",
            summary: "The CRM accepted and sent the message through the configured channel.",
            steps: ["Confirm the correct customer is shown.", "Do not send the same update again merely because the page was slow to refresh.", "Use the customer record or WhatsApp conversation history for the next follow-up."],
          },
          {
            title: "Skipped",
            summary: "The CRM deliberately did not send the message because an eligibility or data rule was not satisfied.",
            steps: ["Check for a missing or invalid phone number.", "Check consent, opt-out and recipient eligibility.", "Confirm that the customer still matches the intended audience.", "Correct the record, then resend only to that customer when appropriate."],
          },
          {
            title: "Failed",
            summary: "The send was attempted but could not be completed.",
            steps: ["Verify the tenant's WhatsApp connection.", "Check the phone number and country code.", "Confirm the message or template is permitted for the conversation.", "Wait for a clear result before retrying once; repeated clicks can create duplicates.", "Ask an administrator to review the connection when several valid customers fail."],
          },
        ],
      },
      {
        title: "Read chatbot conversations and sync contacts to Leads",
        text: "WhatsApp messages is a conversation-history page. It displays chatbot messages and available AI summaries; it is not the Customer Communication sending screen.",
        guideSections: [
          {
            title: "1. Find and read a conversation",
            summary: "Conversations are grouped by contact and shown in date order.",
            steps: ["Open WhatsApp messages.", "Search by name, phone number or message text.", "Select a contact to open the complete bot history.", "Review the contact phone number, message count and conversation dates.", "Expand AI conversation summaries when available, but verify important details in the original messages."],
          },
          {
            title: "2. Sync chatbot contacts to Leads",
            summary: "Lead sync creates missing lead records and updates recognized contacts from the WhatsApp source.",
            steps: ["Select the Sync contacts to leads icon beside the Conversations heading.", "Wait for the created and updated totals.", "Open Leads and search a few synced phone numbers.", "Review the new or updated source, contact information and assignment before beginning follow-up.", "Do not repeatedly sync because a contact is not visible until you have cleared Lead filters and searched by phone."],
            action: ["Open WhatsApp messages", "/communication/whatsapp"],
          },
          {
            title: "3. Refresh safely",
            summary: "Refresh retrieves current conversations; it does not send a message.",
            steps: ["Use Refresh conversations when new bot activity is expected.", "If no conversation appears, verify the integration and confirm that the chatbot stores messages in the connected source.", "If a conversation says No parsed messages, the stored content is not in the supported User/Bot time format."],
          },
        ],
      },
      {
        title: "Create and manage WhatsApp templates",
        text: "WhatsApp templates are reusable messages reviewed by Meta. Create them for campaigns or automated communication that requires an approved template.",
        guideSections: [
          {
            title: "1. Prepare the template",
            summary: "Choose one clear purpose and collect every example value before submission.",
            steps: ["Open Settings > WhatsApp Templates.", "Choose a suitable ready-made template or select Create your own.", "Enter a lowercase name using letters, numbers or underscores.", "Choose the correct Marketing or Utility category and language.", "Write concise content and use numbered Meta variables in order, such as {{1}} and {{2}}."],
          },
          {
            title: "2. Complete and submit",
            summary: "Meta uses the examples and optional media to understand the final customer message.",
            steps: ["Provide a realistic example for every variable.", "Add a header, footer or buttons only when they improve the message.", "Review the phone preview for spelling, variable order and business identity.", "Submit to Meta and wait for the status to change from Pending."],
          },
          {
            title: "3. Use the approval status correctly",
            summary: "Only an approved template can be used in a live campaign or supported automation.",
            steps: ["Use Sync Meta to retrieve the latest status.", "Approved means the template is ready for its permitted purpose.", "Pending means Meta has not completed the review; wait rather than submitting duplicates.", "Rejected means the content must be corrected using the displayed reason and submitted again.", "Automatic messages connects approved content to the related CRM automation when available."],
            action: ["Open WhatsApp Templates", "/settings?tab=whatsapp_templates"],
          },
        ],
        note: "Template approval is controlled by Meta. DigiDARA CRM cannot bypass Meta review, recipient eligibility or WhatsApp messaging rules.",
      },
    ],
  },
  {
    id: "automation",
    title: "AI follow-ups, workflows and campaigns",
    summary: "Configure automated follow-up safely, test rule-based work and launch eligible lead campaigns with clear controls.",
    articles: [
      {
        title: "Configure AI Follow-ups safely",
        text: "AI Follow-ups continues lead conversations according to each lead's temperature, the tenant schedule and administrator safety limits. Configure the controls before enabling automation.",
        guideSections: [
          {
            title: "1. Complete the required connections and access",
            summary: "The selected delivery channel and staff permissions must be ready first.",
            steps: ["Confirm the tenant plan includes AI Follow-ups.", "Connect WhatsApp Business or Gmail in Settings > Company & Integrations for the channel you intend to use.", "Confirm administrators have AI Follow-ups permissions for View, Generate, Send and Run as required.", "Review lead phone numbers, email addresses, owners and consent before enabling outreach."],
          },
          {
            title: "2. Set follow-up timing",
            summary: "Hot, warm and cold leads can wait for different numbers of days between follow-ups.",
            steps: ["Open Settings > AI Follow-ups.", "Set the Hot interval for urgent, high-interest leads.", "Set the Warm interval for interested leads that need more time.", "Set the Cold interval for low-urgency leads.", "Choose the business Start and End time and select the working days when messages may run."],
          },
          {
            title: "3. Set safety limits and delivery",
            summary: "Limits prevent an unlimited sequence or communication through the wrong channel.",
            steps: ["Set Maximum follow-ups from 0 to 10; 0 disables automated outreach.", "Set Stop after no response when the sequence should end early; 0 allows the configured sequence to continue.", "Choose WhatsApp or Email as the preferred channel.", "Leave the AI model unchanged unless the technical administrator has approved another configured model.", "Save the settings while Automation paused so templates and sample leads can be checked first."],
          },
          {
            title: "4. Enable only after a controlled review",
            summary: "Start with a small set of accurate leads and monitor the first results.",
            steps: ["Review the approved Hot and Warm sequence templates.", "Verify a sample lead's temperature, owner, phone, email and next follow-up date.", "Turn Automation enabled on and save.", "Open AI follow-ups and check Due now, Messages sent and Failed after the first run.", "Pause the tenant setting immediately if unexpected recipients or content appear."],
            action: ["Configure AI Follow-ups", "/settings?tab=ai_followups"],
          },
        ],
        note: "Enabling tenant automation does not make inaccurate or ineligible lead data safe. Administrators must review recipient data, consent, templates and delivery results.",
      },
      {
        title: "Review and operate the AI follow-up queue",
        text: "The AI follow-up control center shows what is scheduled, what was sent and why a delivery was skipped or failed. Use it for daily monitoring and controlled manual sends.",
        guideSections: [
          {
            title: "1. Read the dashboard totals",
            summary: "Each total opens the related operational view.",
            steps: ["Active leads shows leads currently participating in follow-up automation.", "Due now shows follow-ups ready for processing; Due today includes later scheduled work.", "Messages sent and Delivered show successful activity.", "Failed requires investigation before retrying.", "Paused or stopped includes leads deliberately prevented from receiving another automated follow-up."],
          },
          {
            title: "2. Find the right lead",
            summary: "Filters reduce the queue without changing any lead or sending a message.",
            steps: ["Search by recipient name or phone.", "Filter by Due, Temperature or Status.", "Administrators can filter by Owner.", "Check Sequence, Next scheduled, WhatsApp, Email and Last message before opening the lead."],
          },
          {
            title: "3. Review, generate and send manually",
            summary: "A manual send still requires the correct recipient, content and permissions.",
            steps: ["Open the lead from the queue.", "Review the phone, email, owner, source, temperature, lead status and scheduled time.", "Select an existing sequence event or generate the next approved sequence message.", "Edit the final message only when the meaning remains accurate and permitted.", "Select Send once and wait for the WhatsApp or Email result.", "Review the provider result and the sequence timeline before another action."],
          },
          {
            title: "4. Run due work and review history",
            summary: "Run due now processes eligible records; it is not a general resend button.",
            steps: ["Use Run due now only when your role includes Run permission.", "Wait for processing to finish instead of clicking repeatedly.", "Open Delivery history to review separate WhatsApp and Email outcomes.", "Use the skip reason or provider error to fix the correct record or connection.", "Confirm the next scheduled time was created after a successful sequence step."],
            action: ["Open AI follow-ups", "/ai-followups"],
          },
        ],
      },
      {
        title: "Manage AI sequence templates and individual leads",
        text: "Hot and Warm sequences contain up to ten approved messages. Administrators can maintain their wording, while authorized operators can pause or resume automation for one lead.",
        guideSections: [
          {
            title: "Manage the 1-to-10 sequence",
            summary: "Each active message becomes the approved source for that temperature and step.",
            steps: ["Open AI follow-ups and select Manage templates.", "Choose HOT 1–10 or WARM 1–10.", "Read the interval shown above the sequence.", "Edit the approved text using only {lead_name}, {service} and {owner_name} placeholders.", "Check the sample preview, keep the message active when it should be available and save that message.", "Use Restore only when the default message should replace the current edited version."],
          },
          {
            title: "Pause one lead",
            summary: "Use a lead-level pause when the overall tenant automation should continue.",
            steps: ["Open the lead from the follow-up queue.", "Review the conversation and delivery history.", "Select Pause automation.", "Confirm the lead shows a paused or stopped reason and no unintended next send remains.", "Keep the reason in the lead history for another employee to understand."],
          },
          {
            title: "Resume one lead carefully",
            summary: "Resume only after the original reason for stopping has been resolved.",
            steps: ["Correct the phone, email, consent, lead status or other problem first.", "Open the same lead and select Resume automation.", "Verify the next scheduled time and sequence step.", "Monitor the next delivery result to confirm the correction worked."],
          },
        ],
        note: "Do not resume a lead that opted out, was converted, was lost, has invalid contact data or otherwise should not receive follow-up communication.",
      },
      {
        title: "Create and test a workflow rule",
        text: "A workflow reacts when a lead's status changes. It can assign a user, create a notification, send WhatsApp or email, or update a custom field when its conditions match.",
        guideSections: [
          {
            title: "1. Plan one clear outcome",
            summary: "A narrow rule is easier to test, understand and stop.",
            steps: ["Write the business outcome before opening the form, such as assign every qualified website lead to Priya.", "Confirm the destination user, message content or custom-field value already exists.", "Check that another workflow does not already perform the same or opposite change.", "Start the new rule as Disabled when it can send messages or change ownership."],
          },
          {
            title: "2. Configure the trigger and conditions",
            summary: "The current workflow trigger is a lead status change.",
            steps: ["Open Workflows and select New Rule.", "Enter a recognizable Name and Description.", "Choose the status under When status changes to.", "Use Only if the source is to narrow the rule when needed.", "Complete any available custom-field conditions.", "Keep Active set to Disabled for the first save."],
          },
          {
            title: "3. Add actions in the intended order",
            summary: "Every matching lead receives all configured actions.",
            steps: ["Assign to user changes the lead owner.", "Create notification alerts the assignee or a specific user; enter a useful title and body.", "Send WhatsApp requires permitted content and a valid connected channel.", "Send email requires a subject, message content and working Gmail connection.", "Update a custom field requires the correct field and value.", "Remove accidental or empty actions before saving."],
          },
          {
            title: "4. Test, enable and monitor",
            summary: "Use a non-critical test lead before exposing the rule to everyday records.",
            steps: ["Save the disabled rule and review its trigger, conditions and actions in the table.", "Prepare one test lead that matches the conditions and one that does not.", "Edit the rule to Active, save it and make the matching status change once.", "Confirm the expected owner, notification, message or field update.", "Select the workflow and read Run history for Success, Skipped or Error details.", "Disable and correct the rule immediately when the outcome differs from the plan."],
            action: ["Open Workflows", "/workflows"],
          },
        ],
        note: "Avoid two active workflows that repeatedly update the same field or cause each other to run. Disable a workflow before changing its trigger or message actions.",
      },
      {
        title: "Use AI chat for CRM questions",
        text: "AI chat answers questions using CRM data the signed-in user is permitted to access. Treat it as a fast assistant for finding and summarizing work, not as the final authority for a critical decision.",
        steps: ["Ask one clear business question at a time.", "Mention the record type, owner, status and date period you mean.", "Use exact names when asking about a particular employee, lead or customer.", "Open the underlying CRM records when an answer affects customers, money, access or compliance.", "Correct source data in the CRM rather than trying to persuade the AI to use an inaccurate value.", "Do not enter passwords, API tokens, payment-card data or information your role should not process."],
        action: ["Open AI chat", "/ai-chat"],
      },
      {
        id: "lead-campaigns",
        title: "Lead Campaigns: complete end-to-end guide",
        text: "Lead Campaigns send planned WhatsApp outreach to an eligible lead audience. Follow these sections in order to configure delivery, create and submit a Meta template, choose content and recipients, test the message, launch safely and monitor every recipient.",
        guideSections: [
          {
            title: "1. Connect your WhatsApp Business account",
            summary: "Campaign sending needs valid Meta credentials for this workspace.",
            steps: ["Open Settings > Company & Integrations.", "Enter the WhatsApp Business Account ID, Meta phone number ID and permanent access token.", "Save the configuration, return to Lead Campaigns and confirm the setup card says WhatsApp connected."],
            action: ["Configure WhatsApp", "/settings?tab=integrations#whatsapp-integration"],
          },
          {
            title: "2. Create the message template",
            summary: "Start with a ready-made message or create content for your exact campaign.",
            steps: ["Open Settings > WhatsApp Templates and choose a ready-made template, or select Create your own.", "Use a lowercase template name with numbers or underscores, then choose Marketing or Utility and a language.", "Write the message body with numbered variables in order, such as {{1}}, {{2}} and {{3}}.", "Provide a realistic example for every variable. You may also add an image header, footer and up to three buttons."],
            action: ["Open WhatsApp Templates", "/settings?tab=whatsapp_templates"],
          },
          {
            title: "3. Submit the template to Meta",
            summary: "Meta reviews the template name, category, content, examples and optional media.",
            steps: ["Review the phone preview and confirm every example value is correct.", "Select Submit to Meta. The submission appears under Your Meta templates.", "Use Sync Meta to refresh its status. A Pending template cannot be used in a live campaign.", "If Meta rejects it, read the rejection reason, revise the content and resubmit."],
            note: "Approval is controlled by Meta. The CRM cannot make a pending or rejected template available for campaign sending.",
          },
          {
            title: "4. Choose an eligible audience",
            summary: "Select the intended leads and review which records the CRM excludes.",
            steps: ["Choose All Leads, Hot Leads, Warm Leads, Cold Leads or Custom Filters.", "For a custom audience, filter by status, source, service, destination, city, owner, branch or created date.", "Review Selected, Eligible and Skipped totals before continuing.", "The CRM excludes recipients with invalid contact data, missing consent, an opt-out or a duplicate phone number."],
          },
          {
            title: "5. Choose the approved template and content",
            summary: "Only campaign-eligible templates with an Approved status can be selected.",
            steps: ["Search templates by name or message, or filter by category, language and image requirement.", "Choose the approved template whose purpose matches your audience.", "Map each numbered variable to the correct CRM field, such as name, service, company or a custom field.", "If the approved template uses an image header, upload the actual campaign image before review."],
          },
          {
            title: "6. Preview and send a test",
            summary: "Verify the completed message before it reaches the full audience.",
            steps: ["Check the WhatsApp preview after variables and media are filled.", "Enter a test recipient with the correct country code and select Send test message.", "Confirm the wording, variable values, image, footer and buttons on the receiving phone.", "Correct the source CRM data or choose another template if the preview is inaccurate."],
          },
          {
            title: "7. Save, schedule or launch",
            summary: "Name the campaign clearly and complete the final compliance check.",
            steps: ["Review the audience, eligible count, skipped count, template, language, category and header.", "Select the consent confirmation only after verifying that the recipients are eligible.", "Use Save Draft to finish later, Schedule campaign for a future time, or Launch campaign to queue it now.", "If the page responds slowly, refresh Campaign Analytics before trying again so you do not create duplicates."],
            action: ["Open Lead Campaigns", "/campaigns"],
          },
          {
            title: "8. Monitor delivery and control the campaign",
            summary: "Use real recipient events to understand what happened after launch.",
            steps: ["Sent means Meta accepted the send; Delivered means it reached the device; Read means the recipient opened it.", "Open the campaign to inspect recipient-level status and failure information.", "Pause or resume an active campaign, cancel one that should stop and export results when required.", "Use Refresh to retrieve the latest campaign and delivery totals."],
          },
        ],
        troubleshooting: [
          ["No approved templates", "Open WhatsApp Templates, select Sync Meta and check whether the template is Pending or Rejected."],
          ["Recipients are skipped", "Check phone format, marketing consent, WhatsApp opt-in, opt-out state and duplicate records."],
          ["Variables look incorrect", "Return to Prepare message and map every template variable to the correct CRM field."],
          ["Campaign cannot launch", "Confirm WhatsApp is connected, the template is approved, required media exists and consent confirmation is selected."],
          ["Delivery is not updating", "Refresh Campaign Analytics, then verify recipient details before attempting another send."],
        ],
      },
    ],
  },
  {
    id: "team-reports",
    title: "Reports, employees and organization",
    summary: "Measure work accurately and give each team member the correct access.",
    articles: [
      {
        title: "Use tenant Reports and reporting periods",
        text: "Reports uses only records from the signed-in tenant. Its tabs update automatically when the tenant adds, changes or removes lead sources, services, employees and CRM records.",
        guideSections: [
          {
            title: "1. Choose one reporting period",
            summary: "The selected period updates the report charts together.",
            steps: ["Open Reports.", "Choose 30 days, 90 days, 6 months, 12 months or All time.", "Wait for the charts to reload before reading the totals.", "Use the same period when comparing two tabs or discussing a result with another employee.", "Remember that current customer and attention totals may remain live even when a historical period is selected."],
          },
          {
            title: "2. Use Overview for the daily business picture",
            summary: "Overview combines growth, conversion, workload and urgent action in one place.",
            steps: ["Review Leads Added, New Customers and Conversion Rate.", "Check Team Members and Services for unexpected changes.", "Open Overdue Tasks when the total is above zero.", "Read Best Performer together with assigned lead volume and completed work.", "Use Decisions that need action now to open the affected CRM records."],
          },
          {
            title: "3. Refresh before making a decision",
            summary: "Refresh retrieves the latest saved tenant data without changing any record.",
            steps: ["Confirm staff have saved recent lead, customer and task updates.", "Select Refresh once.", "Check the generated time and selected period at the bottom.", "Open a source record when a number is surprising rather than estimating why it changed."],
            action: ["Open Reports", "/reports"],
          },
        ],
      },
      {
        title: "Understand the Leads and Conversion reports",
        text: "The Leads and Conversion tabs explain how opportunities entered the CRM, how they progressed and where they stopped.",
        guideSections: [
          {
            title: "Leads tab",
            summary: "Use this tab for lead volume, movement, source quality and aging.",
            steps: ["Total Leads counts leads created in the selected period.", "Open shows work still in progress; Won and Lost show completed outcomes.", "Need Attention combines stale and unassigned work that may require action.", "Lead movement compares added, won and lost records over time.", "Pipeline shows the saved stage distribution.", "Source conversion and Source quality compare acquisition sources.", "Why leads were lost uses the reason saved on Lost records."],
          },
          {
            title: "Conversion tab",
            summary: "Use this tab to compare outcome quality across the same selected lead cohort.",
            steps: ["Conversion Rate is won leads divided by relevant leads in the cohort.", "Average Time to Win measures creation to the saved Won update.", "Loss Rate shows the share recorded as Lost.", "Best Source requires both lead volume and Won outcomes.", "Compare pipeline, business line, source and service charts before drawing a conclusion."],
          },
          {
            title: "Correct an unexpected number",
            summary: "Reports calculate from records; report values are not edited directly.",
            steps: ["Open the linked Leads view.", "Check Created date, Status, Pipeline stage, Source, Service, Assigned Staff and Why Lost.", "Correct the underlying lead only when the saved value is genuinely wrong.", "Return to Reports and select Refresh."],
          },
        ],
      },
      {
        title: "Understand Customers and Services reports",
        text: "Customer reports show relationship health, while Services compares demand, wins and converted customer records across the tenant's current service names.",
        guideSections: [
          {
            title: "Customers tab",
            summary: "Use this tab to monitor growth and relationships that need contact.",
            steps: ["Total Customers is the tenant's current customer total.", "New Customers uses the selected reporting period.", "Active and Follow-up use the saved customer relationship status.", "Contact Overdue identifies active or follow-up customers without contact for at least seven days.", "Customer growth shows newly converted customers over time.", "Customer status and Customers by service use current saved customer information."],
          },
          {
            title: "Services tab",
            summary: "The service list changes automatically as service values appear in tenant leads and customers.",
            steps: ["Services Tracked counts services with lead or customer records.", "Lead Demand counts related leads in the selected period.", "Service Wins counts Won leads.", "Customer Records counts converted customer records.", "Use Service demand for volume and Service conversion for the Won percentage.", "Check inconsistent spelling when the same service appears as two rows."],
          },
          {
            title: "Take action from customer health",
            summary: "The report should lead to a specific CRM update or task.",
            steps: ["Open Review customers under Relationship Attention.", "Contact the customer using the permitted channel.", "Update Last contacted and Relationship status.", "Create a dated task when another action is promised.", "Refresh Reports after the source records are saved."],
          },
        ],
      },
      {
        title: "Understand Team performance and Best Performer",
        text: "Team reporting compares real assigned work and outcomes without an artificial score. It should support coaching and workload decisions, not replace review of the underlying records.",
        guideSections: [
          {
            title: "Read Best Performer correctly",
            summary: "Best Performer uses the selected period and recorded lead outcomes.",
            steps: ["Read the number of Won leads together with Assigned leads.", "Compare Conversion, Tasks completed and Average win time.", "Do not compare a person with one assigned lead to a person handling a much larger workload without context.", "Confirm leads are assigned to the employee who actually owns the work."],
          },
          {
            title: "Use Team conversion and execution",
            summary: "The two charts answer different management questions.",
            steps: ["Team conversion compares Assigned and Won leads.", "Team execution compares Completed, Open and Overdue tasks.", "Team details adds conversion rate, stale leads and department context.", "Open overdue tasks or stale leads before treating a low result as an employee performance issue."],
          },
          {
            title: "Keep comparisons fair",
            summary: "Report quality depends on consistent ownership and timely updates.",
            steps: ["Assign every active lead and task to the responsible employee.", "Record Won or Lost only when the real outcome is known.", "Complete tasks only after the work is finished.", "Reassign open work before deactivating or deleting an employee.", "Use the same period for every employee being compared."],
          },
        ],
      },
      {
        title: "Export and verify a report",
        text: "Export report downloads the permitted operational report for the selected period. Use it for authorized review or backup, then protect the downloaded tenant data.",
        steps: ["Select the required reporting period.", "Refresh and confirm the generated time.", "Select Export report when your role includes Reports > Export.", "Open the downloaded CSV and confirm its period before sharing or analysing it.", "Store it only in an approved location and delete unnecessary local copies.", "If export is unavailable, ask an administrator to check your report permission and subscription access."],
        note: "A downloaded report may contain business and personal data. Do not upload it to an unapproved personal account or public AI service.",
      },
      {
        title: "Add, edit and remove an employee safely",
        text: "Employees controls CRM sign-in accounts, role membership, branch and department. Seat limits and permissions determine whether Add employee is available.",
        guideSections: [
          {
            title: "1. Prepare employee access",
            summary: "Create branches, departments and the role before adding the person.",
            steps: ["Open Settings > Branches & Departments and confirm the required choices exist.", "Open Employees > Roles and select the least-powerful role that supports the job.", "Check that an included or paid user seat is available.", "Prepare the employee's correct full name, phone and unique email address."],
          },
          {
            title: "2. Add the employee",
            summary: "Every required value controls identity, organization or access.",
            steps: ["Open Employees and select Add employee.", "Enter Full name, Phone number and Email address.", "Choose the CRM role, Department and Branch.", "Create and confirm a password of at least eight characters.", "Select Create employee access and wait for confirmation.", "Securely share the workspace code and sign-in instructions; do not send credentials in a public channel."],
          },
          {
            title: "3. Maintain or remove access",
            summary: "Protect current work before changing a person's access.",
            steps: ["Use Edit access to update contact details, role, branch, department, photo or active status.", "An administrator cannot change their own protected role from this screen.", "Deactivate access promptly when a person should no longer sign in.", "Reassign their open leads, customers and tasks.", "Use Delete only when permanent account removal is required; the person's records remain but become unassigned.", "An administrator cannot delete their own account."],
            action: ["Open Employees", "/employees"],
          },
        ],
      },
      {
        title: "Create roles and configure permissions",
        text: "Employees > Roles and Settings > Permissions edit the same tenant role system. Create or delete roles from Employees; use either location to review the page and action permissions.",
        guideSections: [
          {
            title: "1. Design the role before creating it",
            summary: "A role is a reusable job-access profile, not an individual employee account.",
            steps: ["List the pages the job must open.", "List the actions the job must perform, such as View, Create, Update, Delete, Assign, Send, Export or Manage.", "Start with the least access required.", "Use Administrator only for people responsible for workspace configuration, access and billing."],
          },
          {
            title: "2. Create or configure the role",
            summary: "Custom roles depend on the tenant plan; system Administrator and Staff roles remain available.",
            steps: ["Open Employees and select Roles.", "Select Add role, enter a Role name and Description, and choose an existing role under Start from.", "For an existing role, select Configure permissions.", "Enable only the necessary action checkboxes for each page.", "Use Allow all only when every listed action is genuinely required.", "Save and wait for the role-permissions confirmation."],
          },
          {
            title: "3. Test before wider assignment",
            summary: "A saved role affects every employee assigned to it.",
            steps: ["Assign the role to one test employee.", "Sign in with that account and confirm allowed pages and actions.", "Confirm sensitive or unnecessary actions remain hidden.", "Correct the role, retest and obtain manager approval.", "Assign the verified role to the remaining employees."],
          },
          {
            title: "4. Delete a custom role safely",
            summary: "Employees assigned to a deleted custom role are reassigned according to the confirmation behavior.",
            steps: ["Review the role's active and total user counts.", "Choose a replacement role for affected employees when required.", "Confirm their essential access will continue.", "Delete the role only after reassignment is understood.", "Verify the affected employees and their permissions afterward."],
            action: ["Open employee roles", "/employees?tab=roles"],
          },
        ],
        note: "Do not create a separate role for every employee. Create one role for a real job pattern and assign it to everyone with the same responsibilities.",
      },
    ],
  },
  {
    id: "settings",
    title: "Settings: complete guide",
    summary: "Configure company identity, integrations, forms, organization, automation, access and billing.",
    articles: [
      {
        title: "Use Settings and save changes correctly",
        text: "Settings contains tenant-wide configuration. Changes can affect every employee, form, integration and automated message, so administrators should complete and verify one section at a time.",
        guideSections: [
          {
            title: "Know the Settings tabs",
            summary: "Tabs appear according to the signed-in role and subscription plan.",
            steps: ["Company & Integrations manages identity, connected products and delivery channels.", "WhatsApp Templates manages Meta message templates.", "Branches & Departments manages employee organization choices.", "Fields and Forms manages lead capture, sources, columns and pipeline choices.", "AI Follow-ups manages cadence, operating time, limits and preferred channel.", "Permissions manages the same tenant roles shown in Employees > Roles.", "Plan & Billing manages subscription, feature limits and user seats."],
          },
          {
            title: "Save without losing work",
            summary: "Each Settings area has its own save or publish action.",
            steps: ["Change only the intended section.", "Select that section's Save, Publish or Submit action.", "Wait for the success message before opening another tab.", "Reload only after the confirmation appears.", "Return to the affected CRM page and verify the result as a normal user."],
          },
          {
            title: "Control access to Settings",
            summary: "Not every employee should change tenant-wide configuration.",
            steps: ["Give Settings access only to trusted administrators or managers who own the relevant configuration.", "Use least-privilege action permissions.", "Keep billing, integration secrets and role management restricted.", "Record important configuration changes for the team."],
            action: ["Open Settings", "/settings"],
          },
        ],
      },
      {
        title: "Complete Company Profile and workspace identity",
        text: "Company Profile supplies the tenant identity used throughout the CRM and reports. The server-managed workspace code identifies the company when employees sign in.",
        guideSections: [
          {
            title: "Enter the company identity",
            summary: "Required fields are marked with an asterisk.",
            steps: ["Open Settings > Company & Integrations.", "Enter Company name, Company email, Phone, Website and City.", "Add GST number when applicable and a short business tagline when useful.", "Use the official company-controlled contact details rather than an employee's temporary information."],
          },
          {
            title: "Upload the company logo",
            summary: "The logo is shared branding, not a personal profile photo.",
            steps: ["Prepare a clear PNG, JPEG or WebP image no larger than 1 MB.", "Select Upload logo and choose the file.", "Check the preview for cropping and readability.", "Use Remove only when the tenant should return to the default logo."],
          },
          {
            title: "Save and share the workspace code",
            summary: "Employees need the exact workspace code during sign-in.",
            steps: ["Select Save Profile and wait for confirmation.", "Check the company name and logo in the CRM layout.", "Select Copy beside Workspace code.", "Share it privately with authorized employees together with the correct sign-in instructions.", "Never publish the workspace code on a public website or social post."],
            action: ["Open Company & Integrations", "/settings?tab=integrations"],
          },
        ],
      },
      {
        title: "Configure WhatsApp, Gmail and Google Reviews",
        text: "These are workspace-wide delivery integrations. Configure them with company-controlled provider accounts and test each integration before staff depend on it.",
        guideSections: [
          {
            title: "Connect WhatsApp Business",
            summary: "Use the guided connection when available; manual credentials are an advanced fallback.",
            steps: ["Open Settings > Company & Integrations and locate WhatsApp Business.", "Use Prepare WhatsApp connection and complete the Meta flow with an authorized business administrator.", "For manual setup, enter the WhatsApp Business Account ID, Meta App ID, Meta Phone Number ID and current access token.", "Save and confirm the WhatsApp badge shows On or Configured.", "Create a test template or send an authorized test before enabling campaigns or follow-ups."],
          },
          {
            title: "Connect Gmail",
            summary: "Gmail supports permitted email follow-ups and may deliver employee login codes when WhatsApp is unavailable.",
            steps: ["Use a company-controlled Gmail or Google Workspace mailbox.", "Enable the Google security requirements needed to create an app password.", "Enter the Sender Gmail address.", "Enter the Google app password, not the normal mailbox password.", "Save and confirm Gmail shows On or Configured."],
          },
          {
            title: "Configure Google Reviews",
            summary: "The saved URL should open the correct public review form.",
            steps: ["Copy the official Google review URL for the business location.", "Paste it under Google Reviews.", "Save, then open the link in a private browser window.", "Correct the URL if it opens search results, the wrong branch or an administrator-only page."],
          },
        ],
        note: "Never place app passwords, API tokens or Meta credentials in CRM notes, screenshots, support messages or employee chat. Replace any secret that may have been exposed.",
      },
      {
        title: "Connect Voice AI, Automation and incoming lead sources",
        text: "Connected Products links DigiDARA Voice AI or Automation to this tenant. An incoming webhook allows a trusted external source to create leads using workspace-specific credentials.",
        guideSections: [
          {
            title: "Connect a DigiDARA product",
            summary: "The connection code is short-lived and single-use.",
            steps: ["Open Settings > Company & Integrations and locate Connected Products.", "Choose Voice AI or Automation and select Generate connect code.", "Copy the code into that product's DigiDARA CRM connection screen.", "Return to CRM and select Refresh status.", "Confirm the product shows Connected before attempting a lead sync."],
          },
          {
            title: "Sync connected-product leads",
            summary: "Connection and synchronization are separate actions.",
            steps: ["Open Leads after the product is connected.", "Select Sync Voice AI, Sync Chatbot or the matching source action.", "Wait for created and updated totals.", "Search sample phone numbers and verify the source, contact information and assignment.", "Do not repeatedly sync merely because filters hide the new records."],
          },
          {
            title: "Use or rotate the incoming webhook",
            summary: "Only a trusted source should receive the tenant webhook details.",
            steps: ["Generate the incoming webhook when the plan includes it.", "Copy its URL and credentials directly into the authorized external source.", "Send a controlled test and verify the created lead.", "Generate a new URL only when rotation is required; the previous URL stops working immediately.", "Disconnect a product only when future synchronization should stop."],
          },
        ],
        note: "A connection code or webhook credential grants access to this tenant's integration path. Treat it as a secret and never reuse it for another customer workspace.",
      },
      {
        title: "Manage Branches and Departments",
        text: "Branches represent locations or operating units. Departments represent functional teams. Employees use these saved choices during account creation and editing.",
        steps: ["Open Settings > Branches & Departments.", "Add a short, unique branch or department name.", "Avoid duplicates that differ only by spelling, spaces or capitalization.", "Open Employees and assign the new choice to the appropriate people.", "Before deleting a choice, move every affected employee to a valid replacement.", "The final remaining branch or department cannot be deleted because employee records require a valid choice."],
        action: ["Open Branches & Departments", "/settings?tab=employee_setup"],
      },
      {
        title: "Configure Fields and Forms end to end",
        text: "Fields define saved information. Forms decide what users enter. Table columns control list display, Sources identify origin and Pipeline stages describe progress.",
        guideSections: [
          {
            title: "1. Plan the form",
            summary: "Begin with the real business process instead of adding every possible question.",
            steps: ["Choose the lead type the form will serve.", "List the information required at first contact.", "Keep optional details optional unless work cannot continue without them.", "Use clear labels that a new employee and customer can understand."],
          },
          {
            title: "2. Build and preview",
            summary: "A form controls data entry but does not replace existing saved records.",
            steps: ["Open Settings > Fields and Forms and select or create a form type.", "Enter a clear form name and description.", "Add or drag the required fields into the form.", "Reorder them, set labels and placeholders, and mark only necessary fields as required.", "Configure Table columns, Sources and Pipeline stages with consistent names.", "Use the preview to test the order and conditional behavior."],
          },
          {
            title: "3. Publish and test",
            summary: "Saving the editor may not change the form staff currently use until it is published.",
            steps: ["Select Publish lead forms and wait for confirmation.", "Open Leads and select the matching form.", "Add a controlled test lead and verify every mandatory field.", "Check Table and Pipeline views.", "Return to Settings and correct the configuration when the test does not match the intended process."],
            action: ["Open Fields and Forms", "/settings?tab=lead_customization"],
          },
          {
            title: "4. Delete a form safely",
            summary: "Deleting the form definition and deleting its stored data are separate choices.",
            steps: ["Export or back up required records first.", "Select the delete icon beside the form.", "Leave the data checkbox clear to remove only the form while preserving its saved table data.", "Select data deletion only when permanent removal of both form and associated data is approved.", "Confirm, publish when requested and reload to verify the result."],
          },
        ],
        note: "Core mandatory fields protect the minimum usable CRM record and cannot be removed like optional fields. Permanent form-data deletion cannot be undone.",
      },
      {
        title: "Manage WhatsApp Templates and AI Follow-up policy",
        text: "These two Settings tabs control reusable outbound content and automated timing. Complete the integration and safety review before enabling either for live customer communication.",
        guideSections: [
          {
            title: "WhatsApp Templates",
            summary: "Templates are reviewed by Meta and used by campaigns or supported automation.",
            steps: ["Start from a suitable ready-made template or create one.", "Choose the correct category and language.", "Use numbered variables in order and provide realistic examples.", "Review the phone preview and submit to Meta.", "Use Sync Meta until the final Approved or Rejected status appears.", "Use only Approved templates for live sending."],
          },
          {
            title: "AI Follow-up policy",
            summary: "The policy controls tenant-wide cadence, operating time, safety limits and preferred delivery.",
            steps: ["Keep Automation paused during initial configuration.", "Set Hot, Warm and Cold day intervals.", "Choose the allowed start time, end time and working days.", "Set Maximum follow-ups and Stop after no response from 0 to 10.", "Choose WhatsApp or Email and confirm that integration works.", "Review sequence templates and sample leads before enabling automation."],
            action: ["Open AI Follow-ups settings", "/settings?tab=ai_followups"],
          },
        ],
      },
      {
        title: "Manage Permissions without duplicate role setup",
        text: "Settings > Permissions and Employees > Roles display the same tenant roles and permission data. Do not configure them as separate systems.",
        guideSections: [
          {
            title: "Choose the correct entry point",
            summary: "Each location supports a different part of the same workflow.",
            steps: ["Use Employees > Roles to create a custom role, configure an existing role or delete a custom role.", "Use Settings > Permissions for a focused role-by-role page and action review.", "Use Employees > Team to assign the saved role to a person.", "Changes to a role apply to every employee assigned to that role."],
          },
          {
            title: "Review page and action access",
            summary: "Seeing a page and performing an action are separate permissions.",
            steps: ["Select the role.", "Review each CRM page.", "Enable only the actions required for the job, such as View, Create, Update, Delete, Assign, Export, Send, Run or Manage.", "Save and wait for confirmation.", "Test the role with one employee before assigning it broadly."],
          },
          {
            title: "Protect administrator access",
            summary: "Administrator is a protected system role with workspace-wide responsibility.",
            steps: ["Keep the number of administrators small.", "Do not use Administrator merely to fix one missing button.", "Grant the exact missing permission to a suitable role instead.", "Review access when an employee changes job responsibilities or leaves the company."],
            action: ["Open Permissions", "/settings?tab=permissions"],
          },
        ],
      },
      {
        title: "Manage Plan, Billing and user seats",
        text: "Plan & Billing shows the trial or current subscription, included features, usage limits and user seats. Only an authorized administrator should change billing.",
        steps: ["Open Settings > Plan & Billing and confirm the tenant name and current plan.", "During the seven-day trial, review the Premium feature set and prepare the plan decision before expiry.", "Compare Basic at ₹699, Pro at ₹1,499 and Premium at ₹2,499 against the workspace's required pages, automation and seats.", "If included seats are full, review the extra-user price before adding another employee.", "Use only the secure payment action; never send payment-card information to support.", "After payment, refresh and confirm the plan, limits and user-seat allowance updated.", "If the workspace is read-only, complete or correct billing before attempting normal CRM changes."],
        action: ["Open Plan & Billing", "/settings?tab=billing"],
      },
    ],
  },
  {
    id: "troubleshooting",
    title: "Troubleshooting and support",
    summary: "Resolve common problems safely before reporting a bug.",
    articles: [
      {
        title: "A page, tab or button is missing",
        text: "Most missing controls are caused by the signed-in workspace, subscription plan, role permission or the state of the current record.",
        guideSections: [
          {
            title: "1. Check the current context",
            summary: "Confirm that you are looking in the correct place before changing access.",
            steps: ["Confirm the browser address matches the expected CRM page.", "Check that you signed into the correct company workspace.", "Clear page filters and search text.", "Reload once and sign in again only if the session has expired.", "Open another known page to confirm the CRM is responding."],
          },
          {
            title: "2. Check role and plan access",
            summary: "A page permission and an action permission are separate.",
            steps: ["Ask an administrator to open Employees and verify your assigned role.", "Open Employees > Roles or Settings > Permissions and check the affected page and action.", "Confirm the tenant plan includes the feature.", "If user seats are full, resolve the seat limit before adding another employee.", "Do not assign Administrator simply to expose one missing action."],
          },
          {
            title: "3. Check record-specific conditions",
            summary: "Some actions appear only when a record is eligible.",
            steps: ["A customer is created by marking a lead Won; there is no separate Add Customer button.", "Assignment controls may be hidden when the role lacks Assign permission.", "Communication actions may require a valid phone, consent and connected channel.", "Billing may make the workspace read-only.", "Forms and fields may require Publish lead forms before they appear."],
          },
        ],
      },
      {
        title: "A lead, customer or task is missing or duplicated",
        text: "Search, filters, conversion rules and synchronization can make a record appear missing or create the risk of a duplicate. Check the existing data before adding another record.",
        guideSections: [
          {
            title: "Find a missing record",
            summary: "Search by a stable identity value rather than only by name.",
            steps: ["Clear all filters and return to All Leads, All Customers or Team open tasks.", "Search the complete phone number, then email address.", "Check the relevant lead form or category.", "For tasks, check Completed and the assigned employee.", "For a converted lead, search Leads with Won status and then Customers."],
          },
          {
            title: "Handle a duplicate safely",
            summary: "Do not delete records until the correct history and ownership are understood.",
            steps: ["Compare phone, email, source, owner, status and activity history.", "Choose the record with the accurate or most complete history.", "Use Find Duplicates or the available merge/rescore controls when supported.", "Move required information before deleting an incorrect record.", "Recheck reports after the source data is corrected."],
          },
          {
            title: "Check synchronization",
            summary: "Connected-source sync may create a record or update an existing matching contact.",
            steps: ["Wait for the created and updated totals after a sync.", "Search by phone before running the same sync again.", "Verify the source and lead form.", "If the same source repeatedly creates duplicates, capture example IDs and report the issue to support."],
          },
        ],
      },
      {
        title: "A form, field or saved change does not appear",
        text: "Configuration changes can remain unpublished, fail validation or be applied to a different form than the one the user opened.",
        steps: ["Return to Settings > Fields and Forms.", "Confirm the correct form type is selected.", "Check that the field is inside the form, visible and not hidden by a conditional rule.", "Confirm required settings, labels and dropdown choices are valid.", "Select Publish lead forms and wait for confirmation.", "Open Leads, choose the same form type and reload once.", "For other Settings changes, use that section's own Save action and verify the success message.", "If the change disappears after refresh, record the exact steps and report a bug."],
      },
      {
        title: "WhatsApp, Gmail or another integration is not working",
        text: "Integration problems usually come from incomplete provider setup, expired credentials, the wrong tenant connection or recipient restrictions.",
        guideSections: [
          {
            title: "Check the tenant integration",
            summary: "Start with the Settings status rather than repeatedly attempting delivery.",
            steps: ["Open Settings > Company & Integrations.", "Confirm the expected integration shows On, Configured or Connected.", "Verify the provider account belongs to the current company tenant.", "For connected products, select Refresh status.", "For rotated credentials, save the new value and test again once."],
          },
          {
            title: "Check WhatsApp delivery",
            summary: "Connection, template approval and recipient eligibility are separate requirements.",
            steps: ["Verify the phone number and country code.", "Check consent and opt-out status.", "Use Sync Meta and confirm the required template is Approved.", "Review Failed or Skipped reasons in delivery history.", "Do not repeatedly resend when the first attempt is still processing."],
          },
          {
            title: "Check Gmail delivery",
            summary: "The CRM requires an app password rather than the mailbox's normal password.",
            steps: ["Confirm the sender Gmail address is correct.", "Create a current Google app password under the company-controlled account.", "Save it without spaces introduced by copying.", "Confirm Google has not disabled the app password or account access.", "Test with an authorized internal recipient before live customer communication."],
          },
        ],
        note: "Never send provider secrets to support. State whether a secret is configured and include the visible error, but redact the credential itself.",
      },
      {
        title: "A report, workflow or AI follow-up result looks wrong",
        text: "Analytics and automation are driven by saved CRM data. Verify the source record and selected period before treating the output as a software defect.",
        guideSections: [
          {
            title: "Reports",
            summary: "Unexpected totals commonly come from dates, ownership, status or inconsistent names.",
            steps: ["Confirm the Reporting period.", "Select Refresh and check the generated time.", "Open the linked Leads, Customers or Tasks records.", "Check created date, status, stage, source, service, owner and completion state.", "Correct genuine source-data errors and refresh again."],
          },
          {
            title: "Workflows",
            summary: "A workflow runs only when its trigger and every configured condition match.",
            steps: ["Confirm the rule is Active.", "Check the exact status change and source or custom-field conditions.", "Open Run history and read Success, Skipped or Error details.", "Confirm destination users and delivery integrations remain valid.", "Disable the rule before editing a live message or trigger."],
          },
          {
            title: "AI Follow-ups",
            summary: "Tenant policy, lead state, schedule and channel eligibility all affect processing.",
            steps: ["Confirm tenant automation is enabled and Maximum follow-ups is above zero.", "Check working days, business hours and the lead's Next scheduled time.", "Confirm the individual lead is not paused or stopped.", "Review temperature, sequence step and delivery history.", "Use the visible skip reason or provider error before attempting another run."],
          },
        ],
      },
      {
        title: "An employee cannot sign in or has the wrong access",
        text: "Sign-in depends on the correct workspace, active employee account, login details and available verification channel. Access after sign-in depends on the assigned role.",
        steps: ["Confirm the employee is using the exact workspace code.", "Open Employees and verify the email, login ID and Active status.", "If the invitation is pending, use Resend invitation once.", "Confirm the company WhatsApp or Gmail verification channel is working.", "Do not share another employee's account as a workaround.", "After sign-in, verify the assigned role, branch and department.", "If only a page or button is missing, correct the role permission instead of resetting the account.", "For a former employee, deactivate access immediately and reassign open work."],
      },
      {
        title: "Contact support or report a bug with useful evidence",
        text: "Use Contact Support for setup, account, billing and usage questions. Use Report a Bug when the CRM behaves differently from the documented function after basic checks.",
        guideSections: [
          {
            title: "Before contacting support",
            summary: "A short controlled check often resolves the issue or produces better evidence.",
            steps: ["Clear filters and retry the action once.", "Confirm the workspace, plan, permission and record state.", "Write down the page, approximate time and exact visible error.", "Keep the affected record ID or name when it is safe to share."],
          },
          {
            title: "Prepare a useful report",
            summary: "Explain the difference between what happened and what should have happened.",
            steps: ["List the steps in the exact order performed.", "State the actual result.", "State the expected result.", "Include whether the issue happens every time and whether another authorized user sees it.", "Attach a screenshot only after hiding customer-sensitive information and all credentials."],
          },
          {
            title: "Send through the correct route",
            summary: "The CRM prepares the message and environment information for the support team.",
            steps: ["Open the account menu.", "Choose Contact Support for guidance or Report a Bug for broken behavior.", "Review the prepared subject and message.", "Use Gmail, Outlook or Copy Message to send it to support@digidaraaiagents.com.", "Keep the support response connected to the original request."],
            action: ["Contact support", "/contact-support"],
          },
        ],
        note: "Support should never ask for your password, one-time code, app password, API token, access token or complete payment-card details.",
      },
    ],
  },
];

const FAQS = [
  ["Which fields are mandatory when I add a lead?", "Name and Phone Number are always required on a standard new lead form. Complete every additional field marked with an asterisk (*), because administrators can require different fields for each tenant and lead form."],
  ["Why is there no Add Customer button?", "Customers are created only from won leads. Open the correct lead, complete its details, change Status to Won and save. This preserves the source, owner and complete relationship history."],
  ["Why can another employee see a page that I cannot?", "Your accounts may have different roles, permissions or plan access. Ask an administrator to compare the assigned roles in Employees and Settings > Permissions."],
  ["Why did my new field or form not appear in Leads?", "Return to Settings > Fields and Forms, confirm the form contains the field, and select Publish lead forms. Then reload Leads and choose the correct form type."],
  ["Will deleting a form delete lead data?", "Not by default. In the confirmation, leave the data-deletion checkbox clear to remove only the form. Select it only when both the form and its associated data must be permanently removed."],
  ["Why does a deleted form return after refresh?", "The deletion was not persisted or published. Complete the confirmation, publish the configuration if shown and wait for the success message before refreshing."],
  ["Why can I not send a WhatsApp template?", "The WhatsApp integration may be incomplete, the template may still be under Meta review, or the recipient may not be eligible. Check Company & Integrations and the template status."],
  ["Why does a report total look wrong?", "Confirm the date range and filters, then inspect source records for missing or incorrect owner, stage, source, status or date values."],
  ["What should I do before enabling a workflow?", "Use a narrow trigger, verify conditions and action order, test with a non-critical record and ensure another workflow cannot create a loop."],
  ["How do new staff sign in?", "An administrator creates the employee, assigns a role and securely shares the workspace code and login details. The employee should change or protect their password and never share it."],
  ["Can support ask for my password or access token?", "No. Do not include passwords, app passwords, API tokens, payment-card data or one-time codes in a support request."],
  ["When should I report a bug?", "Report a bug after clearing filters, checking permissions and retrying once, when the CRM still behaves differently from the documented function. Include exact steps and the result."],
];

function GuideAction({ action }) {
  const [label, href] = action;
  if (/^https?:\/\//.test(href)) return <a href={href} target="_blank" rel="noreferrer">{label} <IconArrowRight size={16} /></a>;
  return <Link to={href}>{label} <IconArrowRight size={16} /></Link>;
}

function Article({ article }) {
  return <article className="help-article" id={article.id}>
    {article.title && <h3>{article.title}</h3>}
    {article.text && <p>{article.text}</p>}
    {article.steps && <ol>{article.steps.map((step) => <li key={step}>{step}</li>)}</ol>}
    {article.guideSections && <div className="help-campaign-guide">
      {article.guideSections.map((section) => <section key={section.title}>
        <h4>{section.title}</h4>
        <p>{section.summary}</p>
        <ol>{section.steps.map((step) => <li key={step}>{step}</li>)}</ol>
        {section.note && <div className="help-note"><IconBulb size={18} /><span><strong>Important:</strong> {section.note}</span></div>}
        {section.action && <GuideAction action={section.action} />}
      </section>)}
    </div>}
    {article.troubleshooting && <div className="help-campaign-troubleshooting"><h4>Campaign troubleshooting</h4>{article.troubleshooting.map(([problem, solution]) => <details key={problem}><summary>{problem}</summary><p>{solution}</p></details>)}</div>}
    {article.note && <div className="help-note"><IconBulb size={18} /><span><strong>Important:</strong> {article.note}</span></div>}
  </article>;
}

function documentSectionId(title, index) {
  const slug = String(title || "section")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  return `article-section-${index + 1}-${slug}`;
}

function getDocumentOutline(article) {
  const items = [{ id: "article-overview", label: "Overview" }];
  if (article.steps?.length) items.push({ id: "article-steps", label: "Step-by-step" });
  (article.guideSections || []).forEach((section, index) => {
    items.push({ id: documentSectionId(section.title, index), label: section.title });
  });
  if (article.troubleshooting?.length) items.push({ id: "article-troubleshooting", label: "Troubleshooting" });
  return items;
}

function DocumentArticle({ article }) {
  return <article className="help-document-article">
    {article.steps?.length > 0 && <section id="article-steps">
      <h2>Step-by-step</h2>
      <ol>{article.steps.map((step) => <li key={step}>{step}</li>)}</ol>
      {article.action && <GuideAction action={article.action} />}
    </section>}
    {article.guideSections?.map((section, index) => <section id={documentSectionId(section.title, index)} key={section.title}>
      <h2>{section.title}</h2>
      <p>{section.summary}</p>
      <ol>{section.steps.map((step) => <li key={step}>{step}</li>)}</ol>
      {section.note && <div className="help-note"><IconBulb size={18} /><span><strong>Important:</strong> {section.note}</span></div>}
      {section.action && <GuideAction action={section.action} />}
    </section>)}
    {article.troubleshooting?.length > 0 && <section id="article-troubleshooting">
      <h2>Troubleshooting</h2>
      <div className="help-campaign-troubleshooting">{article.troubleshooting.map(([problem, solution]) => <details key={problem}><summary>{problem}</summary><p>{solution}</p></details>)}</div>
    </section>}
    {article.note && <div className="help-note"><IconBulb size={18} /><span><strong>Important:</strong> {article.note}</span></div>}
  </article>;
}

function DocumentOutline({ items, sectionId }) {
  const [activeId, setActiveId] = useState(items[0]?.id || "article-overview");
  const itemIds = items.map((item) => item.id).join("|");

  useEffect(() => {
    const headings = items.map((item) => document.getElementById(item.id)).filter(Boolean);
    if (!headings.length) return undefined;
    const observer = new IntersectionObserver((entries) => {
      const visible = entries
        .filter((entry) => entry.isIntersecting)
        .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (visible[0]) setActiveId(visible[0].target.id);
    }, { rootMargin: "-18% 0px -68% 0px", threshold: 0 });
    headings.forEach((heading) => observer.observe(heading));
    return () => observer.disconnect();
  }, [itemIds]);

  return <aside className="help-document-aside">
    <strong>In this guide</strong>
    <nav aria-label="Article sections">
      {items.map((item) => <a className={activeId === item.id ? "active" : ""} href={`#${item.id}`} key={item.id}>{item.label}</a>)}
    </nav>
    <Link className="help-document-all-link" to={`/help-center?section=${sectionId}`}><IconArrowLeft size={16} />All articles</Link>
  </aside>;
}

function LegacyHelpCenter() {
  const { user } = useAuth();
  const location = useLocation();
  const [query, setQuery] = useState("");
  const normalizedQuery = query.trim().toLowerCase();
  const sections = useMemo(() => {
    if (!normalizedQuery) return SECTIONS;
    return SECTIONS.map((section) => ({
      ...section,
      articles: section.articles.filter((article) => [section.title, section.summary, article.title, article.text, article.note, ...(article.steps || []), ...(article.guideSections || []).flatMap((guide) => [guide.title, guide.summary, guide.note, ...(guide.steps || [])]), ...(article.troubleshooting || []).flat()].join(" ").toLowerCase().includes(normalizedQuery)),
    })).filter((section) => section.articles.length);
  }, [normalizedQuery]);

  useEffect(() => {
    if (!location.hash) return;
    const target = document.getElementById(location.hash.slice(1));
    if (target) window.requestAnimationFrame(() => target.scrollIntoView({ behavior: "smooth", block: "start" }));
  }, [location.hash]);

  return <div className="page help-center-page">
    <section className="help-center-hero">
      <div>
        <span className="eyebrow">DigiDARA AI Powered CRM documentation</span>
        <h2>How can we help?</h2>
        <p>Complete guidance for {user?.tenant?.name || "your workspace"}: every main CRM area, administrator setup, staff workflows and common fixes.</p>
      </div>
      <IconBook2 size={52} />
      <label className="help-center-search">
        <IconSearch size={21} />
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search pages, buttons, forms, WhatsApp, permissions..." aria-label="Search CRM help" />
        {query && <button type="button" onClick={() => setQuery("")}>Clear</button>}
      </label>
    </section>

    <section className="help-role-grid" aria-label="Help by role">
      <div><IconShieldCheck size={23} /><span><strong>Administrators</strong>Set up the company, team, integrations, forms, automation, permissions and billing.</span></div>
      <div><IconUsers size={23} /><span><strong>Staff members</strong>Learn daily lead, customer, task, calendar and communication workflows.</span></div>
      <div><IconHelpCircle size={23} /><span><strong>When something fails</strong>Follow the troubleshooting checks, then send useful details to support.</span></div>
    </section>

    <div className="help-center-layout">
      <aside className="help-toc">
        <strong>On this page</strong>
        {SECTIONS.map((section) => <a key={section.id} href={`#${section.id}`}>{section.title}</a>)}
        <a href="#frequently-asked-questions">Frequently asked questions</a>
        <Link to="/contact-support"><IconLifebuoy size={17} />Contact support</Link>
      </aside>

      <main className="help-center-content">
        {sections.length ? sections.map((section) => <section className="help-section" id={section.id} key={section.id}>
          <header><span>{String(SECTIONS.findIndex((item) => item.id === section.id) + 1).padStart(2, "0")}</span><div><h2>{section.title}</h2><p>{section.summary}</p></div></header>
          <div className="help-articles">{section.articles.map((article) => <Article article={article} key={article.title} />)}</div>
        </section>) : <section className="help-no-results"><IconSearch size={32} /><h2>No documentation matched “{query}”</h2><p>Try a page name such as Leads, Forms, WhatsApp, Permissions or Billing.</p><button className="btn ghost" type="button" onClick={() => setQuery("")}>Show all help</button></section>}

        {!normalizedQuery && <section className="help-section help-faq" id="frequently-asked-questions">
          <header><span>FAQ</span><div><h2>Frequently asked questions</h2><p>Quick answers to the issues users most often face.</p></div></header>
          <div>{FAQS.map(([question, answer], index) => <details key={question} open={index === 0}><summary>{question}</summary><p>{answer}</p></details>)}</div>
        </section>}

        <section className="help-contact-card">
          <div><IconLifebuoy size={28} /><span><strong>Still need help?</strong>Tell the DigiDARA team what you tried and what happened.</span></div>
          <Link className="btn primary" to="/contact-support">Contact support <IconArrowRight size={17} /></Link>
        </section>
      </main>
    </div>
  </div>;
}

const SECTION_ICONS = {
  "getting-started": IconSettings,
  "daily-work": IconTargetArrow,
  customers: IconBriefcase,
  planning: IconCalendarCheck,
  communication: IconMessageCircle,
  automation: IconRobot,
  "team-reports": IconChartBar,
  settings: IconSettings,
  troubleshooting: IconLifebuoy,
};

function SectionIcon({ section, size = 27 }) {
  const Icon = SECTION_ICONS[section.id] || IconRocket;
  return <Icon size={size} />;
}

function HelpSearch({ query, setQuery, compact = false }) {
  return <label className={`help-center-search${compact ? " help-search-compact" : ""}`}>
    <IconSearch size={compact ? 20 : 24} />
    <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search all Help Center articles..." aria-label="Search all CRM help articles" />
    {query && <button type="button" onClick={() => setQuery("")}>Clear</button>}
  </label>;
}

function articleSearchText(section, article) {
  return [
    section.title,
    section.summary,
    article.title,
    article.text,
    article.note,
    ...(article.steps || []),
    ...(article.guideSections || []).flatMap((guide) => [guide.title, guide.summary, guide.note, ...(guide.steps || [])]),
    ...(article.troubleshooting || []).flat(),
  ].filter(Boolean).join(" ").toLowerCase();
}

export default function HelpCenter() {
  const location = useLocation();
  const [query, setQuery] = useState("");
  const normalizedQuery = query.trim().toLowerCase();
  const params = new URLSearchParams(location.search);
  const selectedSection = SECTIONS.find((section) => section.id === params.get("section"));
  const articleIndex = Number(params.get("article"));
  const selectedArticle = params.has("article") && Number.isInteger(articleIndex) ? selectedSection?.articles[articleIndex] : null;
  const documentOutline = selectedArticle ? getDocumentOutline(selectedArticle) : [];
  const searchResults = useMemo(() => {
    if (!normalizedQuery) return [];
    return SECTIONS.flatMap((section) => section.articles.map((article, index) => ({ section, article, index })))
      .filter(({ section, article }) => articleSearchText(section, article).includes(normalizedQuery));
  }, [normalizedQuery]);
  const visibleSections = useMemo(() => {
    if (!normalizedQuery) return SECTIONS;
    return SECTIONS.filter((section) => [
      section.title,
      section.summary,
      ...section.articles.flatMap((article) => [article.title, article.text]),
    ].join(" ").toLowerCase().includes(normalizedQuery));
  }, [normalizedQuery]);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [location.search]);

  if (normalizedQuery) return <div className="page help-center-page help-search-page">
    <Link className="help-back-link" to="/help-center" onClick={() => setQuery("")}><IconArrowLeft size={17} />All guides</Link>
    <HelpSearch query={query} setQuery={setQuery} compact />
    <header className="help-search-heading"><h1>Search results</h1><p>{searchResults.length} {searchResults.length === 1 ? "article" : "articles"} found for “{query.trim()}” across the entire Help Center.</p></header>
    {searchResults.length ? <section className="help-search-results" aria-label="Help Center search results">
      {searchResults.map(({ section, article, index }) => <Link key={`${section.id}-${article.title}`} to={`/help-center?section=${section.id}&article=${index}`} onClick={() => setQuery("")}>
        <span className="help-search-result-icon"><SectionIcon section={section} size={21} /></span>
        <span><small>{section.title}</small><strong>{article.title}</strong><p>{article.text}</p></span>
        <IconChevronRight size={21} />
      </Link>)}
    </section> : <section className="help-no-results"><IconSearch size={32} /><h2>No articles found</h2><p>Try a shorter term such as WhatsApp, Gmail, leads, tasks, permissions or billing.</p><button className="btn ghost" type="button" onClick={() => setQuery("")}>Clear search</button></section>}
  </div>;

  if (selectedArticle) return <div className="page help-center-page help-document-page">
    <HelpSearch query={query} setQuery={setQuery} compact />
    <nav className="help-breadcrumb" aria-label="Breadcrumb">
      <Link to="/help-center">All guides</Link><IconChevronRight size={16} />
      <Link to={`/help-center?section=${selectedSection.id}`}>{selectedSection.title}</Link><IconChevronRight size={16} />
      <span>{selectedArticle.title}</span>
    </nav>
    <div className="help-document-layout">
      <main className="help-document-main">
        <header id="article-overview">
          <h1>{selectedArticle.title}</h1>
          <p>{selectedArticle.text}</p>
          <small className="help-document-updated">Updated: 24 October 2026</small>
        </header>
        <DocumentArticle article={selectedArticle} />
      </main>
      <DocumentOutline items={documentOutline} sectionId={selectedSection.id} />
    </div>
  </div>;

  if (selectedSection) return <div className="page help-center-page help-collection-page">
    <Link className="help-back-link" to="/help-center"><IconArrowLeft size={17} />All guides</Link>
    <HelpSearch query={query} setQuery={setQuery} compact />
    <header className="help-collection-head">
      <span className="help-collection-icon"><SectionIcon section={selectedSection} size={30} /></span>
      <div><h1>{selectedSection.title}</h1><p>{selectedSection.summary}</p></div>
    </header>
    <section className="help-article-list" aria-label={`${selectedSection.title} articles`}>
      {selectedSection.articles.map((article, index) => <Link className={selectedSection.id === "getting-started" && index < 8 ? "help-setup-article" : ""} key={article.title} to={`/help-center?section=${selectedSection.id}&article=${index}`}>
        <span>{selectedSection.id === "getting-started" && index < 8 && <em>{index === 0 ? "START HERE" : `SETUP ${index}`}</em>}<strong>{article.title}</strong><small>{article.text}</small></span><IconChevronRight size={22} />
      </Link>)}
    </section>
  </div>;

  return <div className="page help-center-page help-home-page">
    <section className="help-home-hero">
      <h1>How can we help?</h1>
      <HelpSearch query={query} setQuery={setQuery} />
    </section>

    {visibleSections.length ? <section className="help-collection-grid" aria-label="CRM help categories">
      {visibleSections.map((section) => <Link key={section.id} to={`/help-center?section=${section.id}`}>
        <span className="help-collection-icon"><SectionIcon section={section} /></span>
        <span><strong>{section.title}</strong><small>{section.summary}</small></span>
        <IconArrowRight className="help-card-arrow" size={20} />
      </Link>)}
    </section> : <section className="help-no-results"><IconSearch size={32} /><h2>No articles found</h2><p>Try Leads, WhatsApp, Tasks, Settings or Billing.</p><button className="btn ghost" type="button" onClick={() => setQuery("")}>Clear search</button></section>}

    <section className="help-home-support">
      <span><IconLifebuoy size={22} /><strong>Can’t find what you need?</strong></span>
      <Link className="btn primary" to="/contact-support">Contact support <IconArrowRight size={17} /></Link>
    </section>
  </div>;
}
