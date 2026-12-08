// Wording shown in the Privacy Notice / Terms & Conditions dialog.
// The Privacy Notice paragraphs match the approved text. The Terms text below is
// DRAFT wording so the screen can be reviewed — replace it with the approved GCC
// legal text before launch.

export const LEGAL_DOCS = {
  privacy: {
    title: "Privacy Notice",
    sections: [
      {
        heading: "Why we collect your mobile number",
        body: [
          "Your mobile number will be collected solely for user authentication, complaint identification and retrieval, and providing services through the GCC chatbot.",
          "It will not be used for promotional messages, advertisements or unrelated purposes.",
        ],
      },
      {
        heading: "Your information matters",
        body: [
          "Your information will be handled securely and accessed only for authorised service-related purposes.",
        ],
      },
    ],
  },
  terms: {
    title: "Terms & Conditions",
    draft: true,
    sections: [
      {
        heading: "Use of GCC Assist",
        body: [
          "GCC Assist provides information about Greater Chennai Corporation grievance services. Responses are AI-generated and may need verification against official GCC information.",
        ],
      },
      {
        heading: "Mobile number verification",
        body: [
          "You should only register a mobile number that belongs to you or that you are authorised to use. A one-time password (OTP) will be used to confirm access.",
        ],
      },
      {
        heading: "Guest access",
        body: [
          "Guests can read general FAQs and civic information. Complaint-specific information is available only after mobile number verification.",
        ],
      },
    ],
  },
};
