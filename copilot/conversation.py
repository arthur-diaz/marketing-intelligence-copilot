from dataclasses import dataclass

from copilot.agent import (
    MarketingCopilot,
    AgentResponse,
)


@dataclass
class ConversationTurn:

    message: str
    response: AgentResponse


class CopilotConversation:

    def __init__(
        self,
        agent: MarketingCopilot | None = None,
    ):

        self.agent = (
            agent
            if agent is not None
            else MarketingCopilot()
        )

        self.history: list[ConversationTurn] = []

        self.pending_question: str | None = None

        self.pending_clarification: str | None = None

    def send(
        self,
        message: str,
    ) -> AgentResponse:

        message = message.strip()

        # Reconstruction de la question

        if self.pending_question is not None:

            effective_question = (
                f"Demande initiale : {self.pending_question}\n"
                f"Question de clarification : "
                f"{self.pending_clarification}\n"
                f"Précision de l'utilisateur : {message}"
            )

        else:

            effective_question = message

        # Interrogation du Copilot

        response = self.agent.ask(effective_question)

        # Gestion de la clarification

        if response.status == "needs_clarification":

            self.pending_question = effective_question

            self.pending_clarification = (
                response.clarification_question
                or response.answer
            )

        elif response.status != "error":

            self.pending_question = None

            self.pending_clarification = None

        # Conservation de l'historique

        self.history.append(
            ConversationTurn(
                message=message,
                response=response,
            )
        )

        return response

    def reset(self):

        self.history.clear()

        self.pending_question = None

        self.pending_clarification = None


if __name__ == "__main__":

    print("Initialisation du Marketing Intelligence Copilot...")

    conversation = CopilotConversation()

    print("\nMarketing Intelligence Copilot")
    print("Commandes disponibles : reset, quitter")

    while True:

        message = input("\nVous : ").strip()

        if message.lower() in {"quitter", "exit", "quit"}:

            print("Fin de la conversation.")

            break

        if message.lower() == "reset":

            conversation.reset()

            print("Nouvelle conversation.")

            continue

        if not message:

            continue

        response = conversation.send(message)

        print(f"\nCopilot : {response.answer}")

        print(f"\nStatut : {response.status}")

        if response.limitations:

            print("\nLimites :")

            for limitation in response.limitations:

                print(f"- {limitation}")