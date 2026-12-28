DRILLS = {
    "Java": ("Collections and equality", "What happens if two equal objects have different hash codes in a HashMap?",
             "Equal keys need the same hash code. Write a test inserting one key and looking it up with an equal instance."),
    "Spring Boot": ("Request handling and validation", "How would you stop an invalid request before it changes a record?",
                    "Trace a request from controller to service to repository. Test a validation failure and check that no write occurs."),
    "PostgreSQL": ("Constraints and concurrency", "Two requests insert the same task at once. How would you prevent a duplicate?",
                   "Choose a stable business key and a unique constraint. Test concurrent inserts and explain how you handle a conflict."),
    "React": ("State and effects", "Why might an event fire twice after a component remounts?",
              "Trace effect setup and cleanup. Mount, unmount and remount a component and count active listeners."),
    "JavaScript": ("Asynchronous requests", "What happens if an older search response arrives last?",
                   "Trace two promises. Try aborting the stale request or ignoring it using a request ID."),
    "SQL": ("Joins and grouping", "How would you count tasks per user, including users with zero tasks?",
            "Compare an inner join with a left join. Count a non-null task key and test a user with no matches."),
    "Python": ("Mutable defaults", "Why can a list passed as a default argument retain earlier calls?",
               "Defaults are evaluated at function definition. Compare two calls before and after creating a fresh list inside the function."),
    "Generative AI": ("Grounding and evaluation", "How would you check whether a generated claim is supported?",
                       "Create a tiny evaluation set with missing and conflicting evidence. Check citations against the source and allow abstention."),
    "Docker": ("Image and runtime configuration", "How would you run one image across two environments?",
               "Separate image contents from runtime settings. Demonstrate two configurations without rebuilding."),
    "HTML": ("Accessible forms", "How can a keyboard user identify and correct an invalid field?",
             "Connect labels and error messages to their controls. Tab through the form and test focus after submission."),
    "CSS": ("Responsive layout", "What could make a card overflow on a narrow phone?",
            "Inspect intrinsic widths and long strings. Test wrapping and min-width at 320 pixels."),
    "Git": ("History and collaboration", "How would you undo a shared commit without losing later work?",
            "Practise reverting a commit on a disposable branch and inspect the resulting history."),
    "REST": ("Retries and idempotency", "What if a client retries a create request after a timeout?",
             "Trace a lost response. Test a repeated request with the same idempotency key."),
}



def drill(skill):
    focus,question,study=DRILLS.get(skill,(
        f'Using {skill}', f'When would you choose {skill}, and what limitation would make you reconsider?',
        f'Prepare a small example of {skill}. Compare one alternative and describe a failure or limitation.'))
    return dict(focus=focus,question=question,study=study)
