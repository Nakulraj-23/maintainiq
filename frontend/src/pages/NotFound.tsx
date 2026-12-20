import { Link } from "react-router-dom";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { EmptyState } from "../components/States";

export default function NotFound() {
  return (
    <>
      <PageHeader title="Page not found" />
      <Panel><EmptyState title="There is nothing at this address" action={<Link className="btn btn-primary btn-md" to="/">Go to overview</Link>}>
        Check the link, or use the menu to find what you need.
      </EmptyState></Panel>
    </>
  );
}
